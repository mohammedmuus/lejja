import 'dart:convert';

import 'package:print_bluetooth_thermal/print_bluetooth_thermal.dart';

import 'format.dart';
import 'store.dart';

/// The shop's Bluetooth receipt printer: picked once from the phone's paired
/// devices, then used for a test print and for receipts after each sale.
class ReceiptPrinter {
  ReceiptPrinter._();

  static Future<List<BluetoothInfo>> paired() async {
    if (!await PrintBluetoothThermal.isPermissionBluetoothGranted) return const [];
    if (!await PrintBluetoothThermal.bluetoothEnabled) return const [];
    return PrintBluetoothThermal.pairedBluetooths;
  }

  /// The saved printer as "name|address", or null.
  static Future<String?> saved() => Store().printer();

  static Future<void> choose(BluetoothInfo device) => Store().setPrinter('${device.name}|${device.macAdress}');

  static Future<bool> _ready() async {
    final saved = await ReceiptPrinter.saved();
    if (saved == null || !saved.contains('|')) return false;
    if (await PrintBluetoothThermal.connectionStatus) return true;
    return PrintBluetoothThermal.connect(macPrinterAddress: saved.split('|').last);
  }

  /// Plain ESC/POS: bold title, lines that fit the paper, and a cut.
  static List<int> _ticket(List<String> head, List<(String, String)> lines, List<String> foot, {bool wide = false}) {
    final width = wide ? 48 : 32;
    final out = <int>[0x1B, 0x40];
    void text(String s) => out.addAll(latin1.encode(s.replaceAll(RegExp(r'[^\x20-\x7E]'), '')));
    void center(bool on) => out.addAll([0x1B, 0x61, on ? 1 : 0]);
    void bold(bool on) => out.addAll([0x1B, 0x45, on ? 1 : 0]);
    center(true);
    for (var i = 0; i < head.length; i++) {
      bold(i == 0);
      text('${head[i]}\n');
    }
    bold(false);
    center(false);
    text('${'-' * width}\n');
    for (final (left, right) in lines) {
      final room = width - right.length - 1;
      final l = left.length > room ? left.substring(0, room) : left;
      text('$l${' ' * (width - l.length - right.length)}$right\n');
    }
    text('${'-' * width}\n');
    center(true);
    for (final f in foot) {
      text('$f\n');
    }
    out.addAll([0x0A, 0x0A, 0x0A, 0x1D, 0x56, 0x42, 0x00]);
    return out;
  }

  static Future<bool> test(String shopName, {bool wide = false}) async {
    if (!await _ready()) return false;
    return PrintBluetoothThermal.writeBytes(_ticket([shopName, 'Lejja'], [('Test print', 'OK')], [DateTime.now().toString().substring(0, 16)], wide: wide));
  }

  static Future<bool> receipt(Map<String, dynamic> shop, Map<String, dynamic> sale) async {
    if (!await _ready()) return false;
    final wide = shop['receipt_paper'] == '80';
    final lines = <(String, String)>[
      for (final l in (sale['lines'] as List? ?? const []).cast<Map<String, dynamic>>())
        ('${qty(toNum(l['qty']))} ${l['name']}', money(toNum(l['amount']))),
      if (toInt(sale['discount']) > 0) ('Discount', '-${money(toNum(sale['discount']))}'),
      ('TOTAL TSh', money(toNum(sale['total']))),
    ];
    final head = [if (shop['receipt_name'] != false) '${shop['name'] ?? ''}', 'Receipt ${sale['number'] ?? ''}'];
    return PrintBluetoothThermal.writeBytes(_ticket(head, lines, ['${shop['receipt_footer'] ?? ''}'], wide: wide));
  }
}
