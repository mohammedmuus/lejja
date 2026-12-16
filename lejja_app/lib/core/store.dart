import 'dart:convert';
import 'dart:math';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';

/// What the app keeps between launches in the phone's secure storage
/// (Keystore on Android, Keychain on iPhone). Access tokens are never
/// written down; they live in memory for ten minutes at most.
class Store {
  Store([FlutterSecureStorage? storage]) : _box = storage ?? const FlutterSecureStorage();

  final FlutterSecureStorage _box;

  static const _refresh = 'refresh';
  static const _install = 'install_id';
  static const _unlock = 'unlock_on';
  static const _asked = 'unlock_asked';
  static const _user = 'user';
  static const _shops = 'shops';
  static const _shop = 'shop';
  static const _pin = 'unlock_pin';
  static const _pinFails = 'unlock_pin_fails';
  static const _lang = 'lang';
  static const _theme = 'theme';
  static const _known = 'known';

  Future<String?> refreshToken() => _read(_refresh);

  Future<void> saveRefresh(String value) => _box.write(key: _refresh, value: value);

  Future<String> installId() async {
    final saved = await _read(_install);
    if (saved != null && saved.length >= 32) return saved;
    final random = Random.secure();
    final value = List.generate(32, (_) => random.nextInt(256).toRadixString(16).padLeft(2, '0')).join();
    await _box.write(key: _install, value: value);
    return value;
  }

  Future<bool> unlockOn() async => await _read(_unlock) == '1';

  Future<void> setUnlock(bool on) => _box.write(key: _unlock, value: on ? '1' : '0');

  Future<bool> unlockAsked() async => await _read(_asked) == '1';

  Future<void> markUnlockAsked() => _box.write(key: _asked, value: '1');

  /// The 4 digit PIN that opens the app on this phone only.
  Future<String?> pin() => _read(_pin);

  Future<void> setPin(String? value) => value == null ? _box.delete(key: _pin) : _box.write(key: _pin, value: value);

  Future<int> pinFails() async => int.tryParse(await _read(_pinFails) ?? '') ?? 0;

  Future<void> setPinFails(int n) => _box.write(key: _pinFails, value: '$n');

  Future<String?> lang() => _read(_lang);

  Future<void> setLang(String value) => _box.write(key: _lang, value: value);

  Future<String?> theme() => _read(_theme);

  Future<void> setTheme(String value) => _box.write(key: _theme, value: value);

  /// Someone signed in on this phone before, so the first screen shows Sign in rather than Open your shop.
  Future<bool> known() async => await _read(_known) == '1';

  Future<void> markKnown() => _box.write(key: _known, value: '1');

  /// The receipt printer chosen on this phone, as "name|address".
  Future<String?> printer() => _read('printer');

  Future<void> setPrinter(String value) => _box.write(key: 'printer', value: value);

  Future<String?> shopId() => _read(_shop);

  Future<void> setShopId(String value) => _box.write(key: _shop, value: value);

  Future<Map<String, dynamic>?> user() => _json(_user);

  Future<void> saveUser(Map<String, dynamic> user) => _box.write(key: _user, value: jsonEncode(user));

  Future<List<Map<String, dynamic>>> shops() async {
    final raw = await _read(_shops);
    if (raw == null) return const [];
    try {
      final data = jsonDecode(raw);
      return data is List ? data.whereType<Map<String, dynamic>>().toList() : const [];
    } catch (_) {
      return const [];
    }
  }

  Future<void> saveShops(List<Map<String, dynamic>> shops) => _box.write(key: _shops, value: jsonEncode(shops));

  /// Signing out forgets the account but keeps the install id, language and theme.
  Future<void> forgetAccount() async {
    for (final key in [_refresh, _unlock, _asked, _user, _shops, _shop, _pin, _pinFails]) {
      await _box.delete(key: key);
    }
  }

  Future<Map<String, dynamic>?> _json(String key) async {
    final raw = await _read(key);
    if (raw == null) return null;
    try {
      final data = jsonDecode(raw);
      return data is Map<String, dynamic> ? data : null;
    } catch (_) {
      return null;
    }
  }

  Future<String?> _read(String key) async {
    try {
      return await _box.read(key: key);
    } catch (_) {
      // A keystore that cannot be read is treated as empty, so the person simply signs in again.
      return null;
    }
  }
}
