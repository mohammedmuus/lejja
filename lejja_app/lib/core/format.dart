import 'i18n.dart';

const _months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
const _monthsLong = ['January', 'February', 'March', 'April', 'May', 'June', 'July', 'August', 'September', 'October', 'November', 'December'];
const _days = ['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'];

/// Whole shillings with thousands commas: 1,486,500.
String money(num? value) {
  final n = (value ?? 0).round();
  final s = n.abs().toString().replaceAllMapped(RegExp(r'\B(?=(\d{3})+(?!\d))'), (_) => ',');
  return n < 0 ? '-$s' : s;
}

/// A quantity without trailing zeros: 2, 0.5, 2.25.
String qty(num? value) {
  final v = (value ?? 0).toDouble();
  if (v == v.roundToDouble()) return money(v);
  return v.toStringAsFixed(3).replaceAll(RegExp(r'0+$'), '').replaceAll(RegExp(r'\.$'), '');
}

num toNum(Object? value) {
  if (value is num) return value;
  return num.tryParse('${value ?? ''}'.replaceAll(',', '')) ?? 0;
}

int toInt(Object? value) => toNum(value).round();

DateTime? parseTime(Object? value) {
  final s = '${value ?? ''}';
  if (s.isEmpty) return null;
  return DateTime.tryParse(s)?.toLocal();
}

String two(int n) => n.toString().padLeft(2, '0');

String timeOf(DateTime d) => '${two(d.hour)}:${two(d.minute)}';

String dayShort(DateTime d) => tDate('${d.day} ${_months[d.month - 1]}');

String dayLong(DateTime d) => tDate('${_days[d.weekday - 1]}, ${d.day} ${_monthsLong[d.month - 1]}');

String isoDay(DateTime d) => '${d.year}-${two(d.month)}-${two(d.day)}';

/// 0712 345 678 from 255712345678.
String phoneShown(String? digits) {
  final d = (digits ?? '').replaceAll(RegExp(r'\D'), '');
  if (d.startsWith('255') && d.length == 12) {
    final local = '0${d.substring(3)}';
    return '${local.substring(0, 4)} ${local.substring(4, 7)} ${local.substring(7)}';
  }
  return d.isEmpty ? '' : '+$d';
}
