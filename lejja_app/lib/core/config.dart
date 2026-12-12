import 'dart:io';

import 'package:flutter/foundation.dart';

/// Where the app talks to and how it names itself to the server.
///
/// Debug builds point at the Django server on this PC: 10.0.2.2 is the PC
/// as seen from the Android emulator. For a real phone on the same Wi-Fi,
/// run with `--dart-define=LJ_API=http://192.168.1.20:8000`.
/// Release builds use the demo server until lejja.co.tz is live; a store
/// build can point anywhere with the same LJ_API value.
class AppConfig {
  AppConfig._();

  static const String _override = String.fromEnvironment('LJ_API');
  static const String _live = 'https://lejja.pythonanywhere.com';

  static String get server {
    if (_override.isNotEmpty) return _override.replaceAll(RegExp(r'/+$'), '');
    if (kReleaseMode) return _live;
    return Platform.isAndroid ? 'http://10.0.2.2:8000' : 'http://127.0.0.1:8000';
  }

  static String get api => '$server/api/v1';

  static String get platform => Platform.isIOS ? 'ios' : 'android';

  static String get deviceName => Platform.isIOS ? 'iPhone' : 'Android phone';

  /// Filled from the installed package when the app starts.
  static String version = '1.0.0';

  static const Duration timeout = Duration(seconds: 25);

  /// Ask for the PIN, fingerprint or face again after this long in the background.
  static const Duration lockAfter = Duration(minutes: 5);

  /// How often the app sends saved records and fetches changes while open.
  static const Duration syncEvery = Duration(minutes: 2);
}
