import 'dart:async';
import 'dart:math';

import 'package:material_ui/material_ui.dart';

import 'api.dart';
import 'config.dart';
import 'db.dart';
import 'format.dart';
import 'voice_words.dart';

/// A record id made on the phone. The server keeps it, so a record sent twice is saved once.
String newId() {
  final r = Random.secure();
  final b = List<int>.generate(16, (_) => r.nextInt(256));
  b[6] = (b[6] & 0x0f) | 0x40;
  b[8] = (b[8] & 0x3f) | 0x80;
  final h = b.map((x) => x.toRadixString(16).padLeft(2, '0')).join();
  return '${h.substring(0, 8)}-${h.substring(8, 12)}-${h.substring(12, 16)}-${h.substring(16, 20)}-${h.substring(20)}';
}

/// The open shop's books. Screens read the lists here and call [record] to
/// save. A record is applied on the phone at once and sent when online.
class Books extends ChangeNotifier {
  Books(this.db, this.api, this.shop);

  final LocalDb db;
  final Api api;
  Map<String, dynamic> shop;

  List<Map<String, dynamic>> products = [];
  List<Map<String, dynamic>> customers = [];
  List<Map<String, dynamic>> categories = [];
  List<Map<String, dynamic>> saved = [];
  List<Map<String, dynamic>> members = [];
  List<Map<String, dynamic>> sales = [];
  List<Map<String, dynamic>> expenses = [];
  List<Map<String, dynamic>> payments = [];
  List<Map<String, dynamic>> deliveries = [];
  List<Map<String, dynamic>> quotes = [];
  List<Map<String, dynamic>> refused = [];
  Map<String, dynamic> plan = const {};

  /// The newest Android app the server knows of: {'version', 'url'}, empty when none.
  Map<String, dynamic> latestApp = const {};

  /// The words voice entry listens for: the latest from the server, else the copy built into the app.
  Map<String, dynamic> voice = voiceWords;
  int waiting = 0;
  bool syncing = false;
  bool online = true;
  DateTime? lastSync;
  Timer? _timer;

  List<String> get rights => (shop['rights'] as List?)?.map((e) => '$e').toList() ?? const [];
  bool get isOwner => shop['role'] == 'owner';
  bool may(String right) => isOwner || rights.contains(right);
  bool get readOnly => plan['read_only'] == true;
  String get sells => '${shop['sells'] ?? 'both'}';

  Future<void> start() async {
    final saved = await db.metaJson('voice');
    if (saved != null && saved['products'] is List) voice = saved;
    final p = await db.metaJson('plan');
    if (p != null) plan = p;
    final s = await db.metaJson('shop');
    if (s != null) shop = {...shop, ...s};
    await _load();
    unawaited(sync());
    _timer = Timer.periodic(AppConfig.syncEvery, (_) => sync());
  }

  @override
  void dispose() {
    _timer?.cancel();
    db.close();
    super.dispose();
  }

  Future<void> _load() async {
    products = (await db.all('product'))..sort((a, b) => toInt(b['sold_count']).compareTo(toInt(a['sold_count'])));
    customers = (await db.all('customer'))..sort((a, b) => '${a['name']}'.compareTo('${b['name']}'));
    categories = (await db.all('category'))..sort((a, b) => toInt(a['order']).compareTo(toInt(b['order'])));
    saved = await db.all('saved');
    members = await db.all('member');
    sales = await db.all('sale');
    expenses = await db.all('expense');
    payments = await db.all('payment');
    deliveries = await db.all('delivery');
    quotes = (await db.all('quote'))..sort((a, b) => '${b['at']}'.compareTo('${a['at']}'));
    waiting = await db.waitingCount();
    refused = await db.refused();
    notifyListeners();
  }

  Map<String, dynamic>? product(String id) => products.where((p) => p['id'] == id).firstOrNull;

  Map<String, dynamic>? customer(String? id) => id == null ? null : customers.where((c) => c['id'] == id).firstOrNull;

  // Saving
  /// Applies a record on the phone and queues it for the server. Returns the record id.
  Future<String> record(String kind, Map<String, dynamic> data, {String? id}) async {
    final opId = id ?? newId();
    final at = DateTime.now().toIso8601String();
    final body = {...data, 'at': data['at'] ?? at};
    await _apply(opId, kind, body);
    await db.enqueue(opId, kind, body);
    await _load();
    unawaited(sync());
    return opId;
  }

  Future<void> _apply(String opId, String kind, Map<String, dynamic> d) async {
    switch (kind) {
      case 'sale':
        var cost = 0.0;
        var total = 0;
        final lines = <Map<String, dynamic>>[];
        for (final l in (d['lines'] as List).cast<Map<String, dynamic>>()) {
          final p = product('${l['product']}');
          if (p == null) continue;
          final q = toNum(l['qty']);
          final amount = (q * toNum(l['price'])).round();
          total += amount;
          lines.add({...l, 'name': p['name'], 'amount': amount});
          await _take(p, q, l['mode'] == 'pack');
          cost += q * toNum(p['avg_cost']) * (l['mode'] == 'pack' ? toNum(p['pack_size']) : 1);
        }
        final discount = min(toInt(d['discount']), total);
        await db.put('sale', {
          'id': opId, 'number': null, 'channel': d['channel'], 'method': d['method'], 'customer': d['customer'], 'subtotal': total, 'discount': discount,
          'total': total - discount, 'cost': cost.round(), 'at': d['at'], 'voided': false, 'lines': lines, 'pending': true,
        });
        if (d['method'] == 'credit') await _owe('${d['customer']}', total - discount);
      case 'quote':
        var qtotal = 0;
        final qlines = <Map<String, dynamic>>[];
        for (final l in (d['lines'] as List).cast<Map<String, dynamic>>()) {
          final p = product('${l['product']}');
          if (p == null) continue;
          final amount = (toNum(l['qty']) * toNum(l['price'])).round();
          qtotal += amount;
          qlines.add({...l, 'name': p['name'], 'amount': amount});
        }
        final qdiscount = min(toInt(d['discount']), qtotal);
        await db.put('quote', {
          'id': opId, 'number': null, 'channel': d['channel'], 'name': d['name'] ?? '', 'phone': d['phone'] ?? '', 'subtotal': qtotal,
          'discount': qdiscount, 'total': qtotal - qdiscount, 'state': 'open', 'sale': null, 'at': d['at'], 'lines': qlines, 'pending': true,
        });
      case 'quote_sell':
        final q = await db.one('quote', '${d['quote']}');
        if (q != null && q['state'] == 'open') {
          // The same as a sale with the quotation's lines and prices; the record id is the sale id.
          await _apply(opId, 'sale', {
            'lines': q['lines'], 'channel': q['channel'], 'method': d['method'], 'customer': d['customer'], 'discount': q['discount'], 'at': d['at'],
          });
          await db.put('quote', {...q, 'state': 'sold', 'sale': opId});
        }
      case 'quote_cancel':
        final qc = await db.one('quote', '${d['quote']}');
        if (qc != null && qc['state'] == 'open') await db.put('quote', {...qc, 'state': 'cancelled'});
      case 'sale_void':
        final s = await db.one('sale', '${d['sale']}');
        if (s != null && s['voided'] != true) {
          for (final l in (s['lines'] as List? ?? const []).cast<Map<String, dynamic>>()) {
            final p = product('${l['product']}');
            if (p != null) await _give(p, toNum(l['qty']), l['mode'] == 'pack');
          }
          await db.put('sale', {...s, 'voided': true, 'void_reason': d['reason']});
          if (s['method'] == 'credit') await _owe('${s['customer']}', -toInt(s['total']));
        }
      case 'expense':
        final cat = categories.where((c) => '${c['id']}' == '${d['category']}').firstOrNull;
        await db.put('expense', {
          'id': opId, 'category': d['category'], 'category_name': cat?['name'] ?? '', 'amount': toInt(d['amount']), 'paid_from': d['paid_from'],
          'note': d['note'] ?? '', 'at': d['at'], 'voided': false, 'pending': true,
        });
      case 'expense_void':
        final e = await db.one('expense', '${d['expense']}');
        if (e != null) await db.put('expense', {...e, 'voided': true});
      case 'delivery':
        var dtotal = 0;
        for (final l in (d['lines'] as List).cast<Map<String, dynamic>>()) {
          final p = product('${l['product']}');
          if (p == null) continue;
          final packed = p['kind'] == 'pack';
          final size = packed ? toNum(p['pack_size']) : 1;
          final packs = toNum(l['packs']), units = toNum(l['units']);
          dtotal += (toNum(l['cost_pack']) * (packs + units / size)).round();
          await _store(p, packed ? toInt(p['sealed']) + packs.toInt() : 0, toNum(p['loose']) + (packed ? units : packs * size + units));
        }
        await db.put('delivery', {'id': opId, 'label': '', 'supplier': d['supplier'] ?? '', 'paid_by': d['paid_by'], 'total': dtotal, 'at': d['at'], 'lines': d['lines'], 'pending': true});
      case 'product':
        final old = product('${d['id']}');
        final row = {...?old, ...d, 'id': d['id']};
        if (old == null) {
          row['sold_count'] = 0;
          row['avg_cost'] = d['kind'] == 'pack' && toNum(d['pack_size']) > 0 ? toNum(d['buy_price']) / toNum(d['pack_size']) : toNum(d['buy_price']);
        }
        row['stock_label'] = stockLabel(row);
        await db.put('product', row);
      case 'adjust':
        final pa = product('${d['product']}');
        if (pa != null) {
          final packed = pa['kind'] == 'pack';
          await _store(pa, packed ? toInt(pa['sealed']) + toInt(d['packs']) : 0, toNum(pa['loose']) + toNum(d['units']) + (packed ? 0 : toNum(d['packs'])));
        }
      case 'count':
        final pc = product('${d['product']}');
        if (pc != null) await _store(pc, pc['kind'] == 'pack' ? toInt(d['sealed']) : 0, toNum(d['loose']));
      case 'customer':
        final oldC = customer('${d['id']}');
        await db.put('customer', {...?oldC, ...d, 'owed': oldC?['owed'] ?? toInt(d['opening_balance'])});
      case 'credit_payment':
        await db.put('payment', {'id': opId, 'customer': d['customer'], 'amount': toInt(d['amount']), 'method': d['method'], 'at': d['at'], 'voided': false});
        await _owe('${d['customer']}', -toInt(d['amount']));
      case 'day_close':
        await db.setMetaJson('close_${d['day']}', d);
      case 'saved_expense':
        if (d['delete'] == true) {
          await db.remove('saved', '${d['id']}');
        } else {
          await db.put('saved', {'id': d['id'] ?? opId, 'name': d['name'], 'category': d['category'], 'amount': toInt(d['amount']), 'paid_from': d['paid_from']});
        }
      default:
        break;
    }
  }

  Future<void> _owe(String id, int change) async {
    final c = customer(id);
    if (c == null) return;
    await db.put('customer', {...c, 'owed': toInt(c['owed']) + change});
  }

  Future<void> _store(Map<String, dynamic> p, int sealed, num loose) async {
    final row = {...p, 'sealed': sealed, 'loose': '$loose'};
    row['stock_label'] = stockLabel(row);
    await db.put('product', row);
    final i = products.indexWhere((x) => x['id'] == p['id']);
    if (i >= 0) products[i] = row;
  }

  /// Same rule as the server: retail opens sealed packs when the loose units run short.
  Future<void> _take(Map<String, dynamic> p, num q, bool packs) async {
    var sealed = toInt(p['sealed']);
    var loose = toNum(p['loose']);
    final packed = p['kind'] == 'pack';
    final size = packed ? toNum(p['pack_size']) : 1;
    if (!packed) {
      loose -= q;
    } else if (packs) {
      final fromSealed = min(q.toInt(), max(sealed, 0));
      final short = q.toInt() - fromSealed;
      final fromLoose = min(short, max(loose, 0) ~/ size);
      sealed -= fromSealed + (short - fromLoose);
      loose -= fromLoose * size;
    } else {
      if (loose < q && sealed > 0) {
        final open = min(((q - loose) / size).ceil(), sealed);
        sealed -= open;
        loose += open * size;
      }
      loose -= q;
    }
    await _store(p, packed ? sealed : 0, loose);
  }

  Future<void> _give(Map<String, dynamic> p, num q, bool packs) async {
    final packed = p['kind'] == 'pack';
    if (packed && packs) {
      await _store(p, toInt(p['sealed']) + q.toInt(), toNum(p['loose']));
    } else {
      await _store(p, packed ? toInt(p['sealed']) : 0, toNum(p['loose']) + q);
    }
  }

  static String stockLabel(Map<String, dynamic> p) {
    final loose = toNum(p['loose']);
    final unit = '${p['unit_name'] ?? ''}';
    if (p['kind'] != 'pack') return '${qty(loose)} $unit';
    final sealed = toInt(p['sealed']);
    final size = toNum(p['pack_size']);
    final total = sealed * size + loose;
    if (total < 0) return '${qty(total)} $unit';
    final pack = '$sealed ${p['pack_name'] ?? ''}';
    if (loose == 0) return pack;
    if (sealed == 0) return '${qty(loose)} $unit';
    return '$pack + ${qty(loose)} $unit';
  }

  static bool isLow(Map<String, dynamic> p) {
    final alert = toNum(p['alert_level']);
    if (alert <= 0) return false;
    final main = p['kind'] == 'pack' ? toInt(p['sealed']) + toNum(p['loose']) / max(toNum(p['pack_size']), 1) : toNum(p['loose']);
    return main < alert;
  }

  // Sending and fetching
  Future<void> sync() async {
    if (syncing) return;
    syncing = true;
    notifyListeners();
    try {
      final ops = await db.waiting();
      final pending = ops.where((o) => o['error'] == null).toList();
      if (pending.isNotEmpty) {
        final res = await api.post('/sync/push/', body: {
          'ops': pending.map((o) => {'id': o['id'], 'kind': o['kind'], 'data': o['data']}).toList(),
        });
        for (final r in (res['results'] as List? ?? const []).cast<Map<String, dynamic>>()) {
          final id = '${r['id']}';
          if (r['ok'] == true) {
            await db.done(id);
          } else {
            await db.failed(id, '${r['error'] ?? ''}');
          }
        }
      }
      await _pull();
      online = true;
      lastSync = DateTime.now();
    } on ApiError catch (e) {
      online = !e.offline;
    } finally {
      syncing = false;
      await _load();
    }
  }

  Future<void> _pull() async {
    final since = await db.meta('since');
    final data = await api.get('/sync/pull/', query: since == null ? null : {'since': since});
    final full = data['full'] == true;
    if (data['app'] is Map) latestApp = Map<String, dynamic>.from(data['app'] as Map);
    if (full) {
      await db.replaceAll('product', data['products'] as List? ?? const []);
    } else {
      await db.putAll('product', data['products'] as List? ?? const []);
    }
    await db.replaceAll('customer', data['customers'] as List? ?? const []);
    await db.replaceAll('category', data['categories'] as List? ?? const []);
    await db.replaceAll('saved', data['saved_expenses'] as List? ?? const []);
    await db.replaceAll('member', data['members'] as List? ?? const []);
    // Server copies replace the phone's own until they are confirmed.
    for (final kind in ['sale', 'expense', 'delivery', 'quote']) {
      final pending = (await db.all(kind)).where((r) => r['pending'] == true).map((r) => '${r['id']}').toSet();
      final waitingIds = (await db.waiting()).map((o) => '${o['id']}').toSet();
      for (final id in pending.difference(waitingIds)) {
        await db.remove(kind, id);
      }
    }
    await db.putAll('sale', data['sales'] as List? ?? const []);
    await db.putAll('expense', data['expenses'] as List? ?? const []);
    await db.putAll('payment', data['payments'] as List? ?? const []);
    await db.putAll('delivery', data['deliveries'] as List? ?? const []);
    await db.putAll('quote', data['quotations'] as List? ?? const []);
    if (data['shop'] is Map<String, dynamic>) {
      shop = {...shop, ...data['shop'] as Map<String, dynamic>};
      await db.setMetaJson('shop', shop);
    }
    if (data['plan'] is Map<String, dynamic>) {
      plan = data['plan'] as Map<String, dynamic>;
      await db.setMetaJson('plan', plan);
    }
    await db.setMeta('since', '${data['server_time']}');
    await _voiceWords();
  }

  /// Downloads the voice words only when they changed in management.
  Future<void> _voiceWords() async {
    final have = await db.meta('voice_version');
    final res = await api.get('/voice-words/', query: have == null ? null : {'version': have});
    if (res['changed'] == true && res['words'] is Map<String, dynamic>) {
      voice = res['words'] as Map<String, dynamic>;
      await db.setMetaJson('voice', voice);
      await db.setMeta('voice_version', '${res['version']}');
    }
  }

  /// Takes a refused record off the list after the person has seen it.
  Future<void> dismiss(String id) async {
    await db.done(id);
    await _load();
  }

  // Figures for the screens, from the books on this phone
  bool _sameDay(Object? at, DateTime day) {
    final d = parseTime(at);
    return d != null && d.year == day.year && d.month == day.month && d.day == day.day;
  }

  List<Map<String, dynamic>> salesOn(DateTime day) => sales.where((s) => _sameDay(s['at'], day)).toList()
    ..sort((a, b) => '${b['at']}'.compareTo('${a['at']}'));

  Map<String, num> dayFigures(DateTime day) {
    final out = <String, num>{'net': 0, 'cost': 0, 'count': 0, 'cash': 0, 'mpesa': 0, 'bank': 0, 'credit': 0};
    for (final s in salesOn(day).where((s) => s['voided'] != true)) {
      out['net'] = out['net']! + toNum(s['total']);
      out['cost'] = out['cost']! + toNum(s['cost']);
      out['count'] = out['count']! + 1;
      final m = '${s['method']}';
      out[m] = (out[m] ?? 0) + toNum(s['total']);
    }
    out['profit'] = out['net']! - out['cost']!;
    return out;
  }

  /// What the cash drawer should hold at the end of a day.
  Map<String, num> expectedCash(DateTime day) {
    final f = dayFigures(day);
    final collected = payments.where((p) => p['voided'] != true && p['method'] == 'cash' && _sameDay(p['at'], day)).fold<num>(0, (a, p) => a + toNum(p['amount']));
    final paidOut = expenses.where((e) => e['voided'] != true && e['paid_from'] == 'cash' && _sameDay(e['at'], day)).fold<num>(0, (a, e) => a + toNum(e['amount']));
    final opening = toNum(shop['opening_cash']);
    return {'opening': opening, 'cash': f['cash']!, 'collected': collected, 'paid_out': paidOut, 'expected': opening + f['cash']! + collected - paidOut,
      'mpesa': f['mpesa']!, 'bank': f['bank']!, 'credit': f['credit']!};
  }

  int get owedTotal => customers.fold<int>(0, (a, c) => a + max(0, toInt(c['owed'])));
}
