/// Reads a spoken delivery or sale, such as "katoni ishirini za maji" or
/// "maji katoni tano na sukari mifuko mbili bei elfu sitini", into products,
/// numbers, units and prices. Only the text from the phone's speech
/// recognition is read; no recording is kept. Same rules as the web page.
class Heard {
  Heard(this.product, this.qty, this.unit, this.cost);

  final Map<String, dynamic> product;
  final num qty;

  /// The unit word heard (carton, bag, bottle), or null.
  final String? unit;

  /// The price heard after "bei", "price" or "at", or 0.
  final int cost;
}

class VoiceReader {
  VoiceReader(this.words, List<Map<String, dynamic>> products) {
    final numbers = (words['numbers'] as Map?) ?? const {};
    numbers.forEach((value, list) {
      for (final w in (list as List? ?? const [])) {
        if (w != 'a' && w != 'an') _nums.add(MapEntry('$w', num.parse('$value')));
      }
    });
    ((words['fractions'] as Map?) ?? const {}).forEach((value, list) {
      for (final w in (list as List? ?? const [])) {
        _nums.add(MapEntry('$w', num.parse('$value')));
      }
    });
    // Kiswahili counts take the noun's prefix: mifuko mitano, magunia matatu.
    const extra = {'miwili': 2, 'mitatu': 3, 'minne': 4, 'mitano': 5, 'minane': 8, 'mawili': 2, 'matatu': 3, 'manne': 4, 'matano': 5, 'manane': 8};
    extra.forEach((w, v) {
      if (!_nums.any((e) => e.key == w)) _nums.add(MapEntry(w, v));
    });
    _nums.sort((a, b) => b.key.length.compareTo(a.key.length));
    _join = [for (final w in (words['joiners'] as List? ?? const ['na', 'and'])) '$w'];
    for (final p in products) {
      _say.add(MapEntry(p, _sayings(p)));
    }
  }

  final Map<String, dynamic> words;
  final List<MapEntry<String, num>> _nums = [];
  final List<MapEntry<Map<String, dynamic>, List<String>>> _say = [];
  List<String> _join = const ['na', 'and'];

  static const packUnits = ['carton', 'bag', 'crate', 'bale', 'tray', 'jerrycan', 'packet', 'dozen', 'roll', 'tin'];

  List<String> _sayings(Map<String, dynamic> p) {
    final name = '${p['name']}'.toLowerCase();
    final list = <String>[name];
    for (final w in name.replaceAll(RegExp(r'[()]'), ' ').split(RegExp(r'\s+'))) {
      if (w.length > 3) list.add(w);
    }
    for (final d in (words['products'] as List? ?? const [])) {
      final m = d as Map;
      final en = '${m['en'] ?? ''}'.toLowerCase();
      final sw = '${m['sw'] ?? ''}'.toLowerCase();
      if ((en.isNotEmpty && name.contains(en)) || (sw.isNotEmpty && name.contains(sw))) {
        list.addAll([for (final s in (m['say'] as List? ?? const [])) '$s'.toLowerCase()]);
        for (final w in sw.split(RegExp(r'\s+'))) {
          if (w.length > 3) list.add(w);
        }
      }
    }
    final unique = list.where((w) => w.isNotEmpty).toSet().toList()..sort((a, b) => b.length.compareTo(a.length));
    return unique;
  }

  String? unitOf(String token) {
    final units = (words['units'] as Map?) ?? const {};
    for (final e in units.entries) {
      if ((e.value as List? ?? const []).contains(token)) return '${e.key}';
    }
    return null;
  }

  MapEntry<num, int>? _numAt(List<String> t, int i) {
    if (i >= t.length) return null;
    if (RegExp(r'^\d+([.,]\d+)?$').hasMatch(t[i])) return MapEntry(num.parse(t[i].replaceAll(',', '.')), 1);
    for (final e in _nums) {
      final parts = e.key.split(' ');
      if (i + parts.length <= t.length && t.sublist(i, i + parts.length).join(' ') == e.key) return MapEntry(e.value, parts.length);
    }
    return null;
  }

  /// Tens and units: "ishirini na tano", "twenty five"; stops before "na mia" or "na elfu".
  MapEntry<num, int>? _small(List<String> t, int i) {
    final first = _numAt(t, i);
    if (first == null || first.key >= 100) return null;
    var value = first.key;
    var j = i + first.value;
    while (j < t.length) {
      final k = _join.contains(t[j]) ? j + 1 : j;
      final n = _numAt(t, k);
      if (n == null || n.key >= 100 || n.key >= value || value % 10 != 0) break;
      value += n.key;
      j = k + n.value;
    }
    return MapEntry(value, j - i);
  }

  /// A number and how many words it used: "elfu tisa na mia tano" is 9500.
  MapEntry<num, int>? readNumber(List<String> t) {
    num total = 0, current = 0;
    var i = 0;
    var found = false;
    while (i < t.length) {
      if (found && _join.contains(t[i]) && _numAt(t, i + 1) != null) {
        i += 1;
        continue;
      }
      final n = _numAt(t, i);
      if (n == null) break;
      found = true;
      if (n.key == 100 || n.key >= 1000) {
        var mult = current;
        var used = n.value;
        if (mult == 0) {
          final after = _small(t, i + n.value);
          mult = after?.key ?? 1;
          used += after?.value ?? 0;
        }
        if (n.key == 100) {
          current = mult * 100;
        } else {
          total += mult * n.key;
          current = 0;
        }
        i += used;
        continue;
      }
      if (current != 0 && current % 10 == 0 && n.key < 10) {
        current += n.key;
        i += n.value;
        continue;
      }
      if (current != 0 && n.key < current) {
        current += n.key;
        i += n.value;
        continue;
      }
      if (current != 0) break;
      final small = _small(t, i);
      current = small?.key ?? n.key;
      i += small?.value ?? n.value;
    }
    return found ? MapEntry(total + current, i) : null;
  }

  static bool _priceWord(String w) => w == 'bei' || w == 'price' || w == 'at' || w == '@' || w == 'kwa';

  ({num? qty, String? unit, int cost, int last}) _scan(List<String> t, int from, int to) {
    num? qty;
    String? unit;
    var cost = 0;
    var last = from;
    for (var i = from; i < to; i++) {
      final u = unitOf(t[i]);
      if (u != null && unit == null) {
        unit = u;
        last = i + 1;
        continue;
      }
      if (_priceWord(t[i])) {
        final pr = readNumber(t.sublist(i + 1, to));
        if (pr != null) {
          cost = pr.key.round();
          last = i + 1 + pr.value;
          break;
        }
        continue;
      }
      if (qty == null) {
        final r = readNumber(t.sublist(i, to));
        if (r != null) {
          qty = r.key;
          i += r.value - 1;
          last = i + 1;
        }
      }
    }
    return (qty: qty, unit: unit, cost: cost, last: last);
  }

  /// Every product heard, with the number nearest to it.
  List<Heard> read(String text) {
    final t = text.toLowerCase().replaceAll(RegExp(r'[.,!?;:]'), ' ').split(RegExp(r'\s+')).where((w) => w.isNotEmpty).toList();
    final taken = List<bool>.filled(t.length, false);
    final hits = <({Map<String, dynamic> p, int start, int end})>[];
    for (final s in _say) {
      var done = false;
      for (final w in s.value) {
        final parts = w.split(' ');
        for (var i = 0; i + parts.length <= t.length; i++) {
          if (t.sublist(i, i + parts.length).join(' ') != w) continue;
          if (List.generate(parts.length, (k) => taken[i + k]).any((x) => x)) continue;
          for (var k = 0; k < parts.length; k++) {
            taken[i + k] = true;
          }
          hits.add((p: s.key, start: i, end: i + parts.length));
          done = true;
          break;
        }
        if (done) break;
      }
    }
    hits.sort((a, b) => a.start.compareTo(b.start));
    final out = <Heard>[];
    var used = 0;
    for (var n = 0; n < hits.length; n++) {
      final h = hits[n];
      final next = n + 1 < hits.length ? hits[n + 1].start : t.length;
      var got = _scan(t, used, h.start);
      final tail = _scan(t, h.end, next);
      if (got.qty == null) {
        got = tail;
        used = tail.last;
      } else {
        final cost = got.cost != 0 ? got.cost : tail.cost;
        got = (qty: got.qty, unit: got.unit ?? tail.unit, cost: cost, last: got.last);
        used = tail.cost != 0 ? tail.last : h.end;
      }
      out.add(Heard(h.p, got.qty ?? 1, got.unit, got.cost));
    }
    return out;
  }
}
