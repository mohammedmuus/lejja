import 'package:flutter/widgets.dart';
import 'package:material_ui/material_ui.dart' show ThemeMode;
import 'package:package_info_plus/package_info_plus.dart';

import 'api.dart';
import 'biometrics.dart';
import 'books.dart';
import 'config.dart';
import 'db.dart';
import 'i18n.dart';
import 'store.dart';

enum Stage { starting, offline, update, signedOut, locked, owner, choose, signedIn }

/// Who is signed in, which shop is open and what the app shows first.
class Session extends ChangeNotifier with WidgetsBindingObserver {
  Session({Store? store, Biometrics? biometrics}) : store = store ?? Store(), biometrics = biometrics ?? Biometrics() {
    api = Api(this.store)
      ..onSessionEnded = _ended
      ..onUpdateRequired = _mustUpdate;
  }

  final Store store;
  final Biometrics biometrics;
  late final Api api;

  Stage stage = Stage.starting;
  Map<String, dynamic> config = const {};
  Map<String, dynamic> user = const {};
  List<Map<String, dynamic>> shops = const [];
  Books? books;
  String? notice;

  /// A one-time line shown once the shop opens, such as after an account deletion was cancelled.
  String? flash;
  bool unlockOn = false;
  bool pinOn = false;
  bool offerUnlock = false;
  static const pinTries = 5;
  DateTime? _leftAt;

  String get name => '${user['name'] ?? ''}';

  /// The account owns at least one shop, so it opens on the dashboard of all its shops.
  bool get isOwner => user['owner'] == true;

  /// Owners and staff of several shops can go back to their list of shops.
  bool get manyShops => isOwner || shops.length > 1;

  /// The first screen shows Open your shop to new people and Sign in to people who used this phone before.
  bool known = false;
  bool get signupOpen => config['signup_open'] != false;

  // Opening the app
  Future<void> start() async {
    WidgetsBinding.instance.addObserver(this);
    Prefs.lang.value = await store.lang() ?? 'sw';
    Prefs.theme.value = await store.theme() == 'dark' ? ThemeMode.dark : ThemeMode.light;
    known = await store.known();
    try {
      AppConfig.version = (await PackageInfo.fromPlatform()).version;
    } catch (_) {}
    await _open();
  }

  Future<void> retry() async {
    _go(Stage.starting);
    await _open();
  }

  Future<void> _open() async {
    try {
      config = await api.get('/config/', auth: false);
    } on ApiError catch (e) {
      if (e.status == 426) return;
      if (e.offline && await store.refreshToken() == null) {
        _go(Stage.offline);
        return;
      }
    }
    if (_tooOld()) {
      _go(Stage.update);
      return;
    }
    if (await store.refreshToken() == null) {
      _go(Stage.signedOut);
      return;
    }
    user = await store.user() ?? const {};
    shops = await store.shops();
    unlockOn = await store.unlockOn();
    pinOn = unlockOn && await store.pin() != null;
    if (unlockOn) {
      _go(Stage.locked);
      return;
    }
    await _resume();
  }

  bool _tooOld() {
    final lowest = '${config[AppConfig.platform == 'ios' ? 'min_ios' : 'min_android'] ?? ''}';
    return _compare(AppConfig.version, lowest) < 0;
  }

  /// True when version [a] is newer than [b], as in 1.2.0 against 1.1.9.
  static bool newer(String a, String b) => _compare(a, b) > 0;

  static int _compare(String a, String b) {
    List<int> parts(String v) => RegExp(r'\d+').allMatches(v).take(3).map((m) => int.parse(m.group(0)!)).toList();
    final x = parts(a), y = parts(b);
    if (y.length < 3 || x.length < 3) return 0;
    for (var i = 0; i < 3; i++) {
      if (x[i] != y[i]) return x[i] - y[i];
    }
    return 0;
  }

  /// Picks the stored sign in back up. Without internet the shop still opens from the phone's books.
  Future<void> _resume() async {
    try {
      final ok = await api.refresh();
      if (!ok) {
        await _signedOutLocally(t('Please sign in again.'));
        return;
      }
      try {
        await _takeMe(await api.get('/me/'));
      } on ApiError catch (_) {}
      await _land();
    } on ApiError catch (e) {
      if (e.status == 426) return;
      if (e.offline && shops.isNotEmpty) {
        await _openShop();
        return;
      }
      _go(Stage.offline);
    }
  }

  Future<void> _takeMe(Map<String, dynamic> data) async {
    if (data['user'] is Map<String, dynamic>) {
      user = data['user'] as Map<String, dynamic>;
      await store.saveUser(user);
    }
    if (data['shops'] is List) {
      shops = (data['shops'] as List).whereType<Map<String, dynamic>>().toList();
      await store.saveShops(shops);
    }
  }

  Future<void> _openShop([String? id]) async {
    if (shops.isEmpty) {
      await _signedOutLocally(t('You are not in a shop yet'));
      return;
    }
    final wanted = id ?? await store.shopId();
    final shop = shops.firstWhere((s) => s['id'] == wanted, orElse: () => shops.first);
    await store.setShopId('${shop['id']}');
    books?.dispose();
    api.shopId = '${shop['id']}';
    final db = await LocalDb.open('${shop['id']}');
    books = Books(db, api, Map<String, dynamic>.from(shop))..plan = (shop['plan'] as Map<String, dynamic>?) ?? const {};
    await books!.start();
    _go(Stage.signedIn);
  }

  Future<void> switchShop(String id) => _openShop(id);

  /// Where a signed in person starts: owners on all their shops, staff of several shops on the list of their shops.
  Future<void> _land() async {
    if (isOwner) {
      _closeBooks();
      _go(Stage.owner);
    } else if (shops.length > 1) {
      _closeBooks();
      _go(Stage.choose);
    } else {
      await _openShop();
    }
  }

  /// Leaves the open shop for the dashboard of all shops, or the list of the person's shops.
  Future<void> showShops() async {
    await books?.sync();
    try {
      await _takeMe(await api.get('/me/'));
    } on ApiError catch (_) {}
    _closeBooks();
    _go(isOwner ? Stage.owner : Stage.choose);
  }

  /// Fetches the account's shops again, after the owner adds one.
  Future<void> refreshShops() async {
    try {
      await _takeMe(await api.get('/me/'));
      notifyListeners();
    } on ApiError catch (_) {}
  }

  void _closeBooks() {
    final old = books;
    books = null;
    api.shopId = '';
    old?.dispose();
  }

  // Signing in
  Future<Map<String, dynamic>> deviceFields() async => {'platform': AppConfig.platform, 'device_name': AppConfig.deviceName, 'install_id': await store.installId()};

  Future<void> accept(Map<String, dynamic> data) async {
    await api.acceptTokens(data);
    await _takeMe(data);
    final lang = '${user['lang'] ?? ''}';
    if (lang == 'en' || lang == 'sw') await setLang(lang, tell: false);
    notice = null;
    flash = data['notice'] is String ? data['notice'] as String : null;
    offerUnlock = !await store.unlockAsked();
    known = true;
    await store.markKnown();
    await _land();
  }

  // Language and theme
  Future<void> setLang(String lang, {bool tell = true}) async {
    Prefs.lang.value = lang;
    await store.setLang(lang);
    notifyListeners();
    if (tell && _inside) {
      try {
        await api.post('/me/', body: {'lang': lang});
      } catch (_) {}
    }
  }

  Future<void> toggleTheme() async {
    final dark = Prefs.theme.value != ThemeMode.dark;
    Prefs.theme.value = dark ? ThemeMode.dark : ThemeMode.light;
    await store.setTheme(dark ? 'dark' : 'light');
    notifyListeners();
  }

  // Fingerprint, face or PIN unlock
  Future<void> answerUnlockOffer(bool yes) async {
    offerUnlock = false;
    await store.markUnlockAsked();
    if (yes && await biometrics.check()) {
      unlockOn = true;
      pinOn = false;
      await store.setPin(null);
      await store.setUnlock(true);
    }
    notifyListeners();
  }

  Future<bool> unlock() async {
    if (!await biometrics.check()) return false;
    await _resume();
    return true;
  }

  static bool validPin(String pin) => RegExp(r'^\d{4}$').hasMatch(pin);

  Future<void> setPin(String pin) async {
    if (!validPin(pin)) return;
    await store.setPin(pin);
    await store.setPinFails(0);
    await store.setUnlock(true);
    await store.markUnlockAsked();
    unlockOn = true;
    pinOn = true;
    offerUnlock = false;
    notifyListeners();
  }

  Future<bool> useBiometrics() async {
    if (!await biometrics.check()) return false;
    await store.setPin(null);
    await store.setUnlock(true);
    await store.markUnlockAsked();
    unlockOn = true;
    pinOn = false;
    notifyListeners();
    return true;
  }

  Future<void> turnOffUnlock() async {
    await store.setPin(null);
    await store.setUnlock(false);
    await store.markUnlockAsked();
    unlockOn = false;
    pinOn = false;
    notifyListeners();
  }

  Future<void> declineUnlockOffer() async {
    offerUnlock = false;
    await store.markUnlockAsked();
    notifyListeners();
  }

  /// Checks the PIN. Returns the tries left, or 0 after the last wrong try, when the app signs out.
  Future<int> unlockWithPin(String pin) async {
    final saved = await store.pin();
    if (saved != null && validPin(pin) && _same(saved, pin)) {
      await store.setPinFails(0);
      await _resume();
      return pinTries;
    }
    final fails = await store.pinFails() + 1;
    await store.setPinFails(fails);
    if (fails >= pinTries) {
      await _signedOutLocally(t('Too many wrong PINs. Please sign in again.'));
      return 0;
    }
    return pinTries - fails;
  }

  static bool _same(String a, String b) {
    if (a.length != b.length) return false;
    var diff = 0;
    for (var i = 0; i < a.length; i++) {
      diff |= a.codeUnitAt(i) ^ b.codeUnitAt(i);
    }
    return diff == 0;
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState state) {
    if (state == AppLifecycleState.paused || state == AppLifecycleState.hidden) {
      _leftAt ??= DateTime.now();
    } else if (state == AppLifecycleState.resumed) {
      final left = _leftAt;
      _leftAt = null;
      if (_inside && unlockOn && left != null && DateTime.now().difference(left) >= AppConfig.lockAfter) {
        api.clearTokens();
        _go(Stage.locked);
      } else if (stage == Stage.signedIn) {
        books?.sync();
      }
    }
  }

  // Signing out
  Future<void> signOut({bool everywhere = false}) async {
    await books?.sync();
    try {
      await api.post(everywhere ? '/auth/signout-everywhere/' : '/auth/signout/');
    } catch (_) {}
    await _signedOutLocally(everywhere ? t('Signed out on every device.') : t('Signed out successfully.'));
  }

  Future<void> endLocally(String message) => _signedOutLocally(message);

  Future<void> _signedOutLocally(String? message) async {
    api.clearTokens();
    api.shopId = '';
    final old = books;
    books = null;
    old?.dispose();
    for (final s in shops) {
      await LocalDb.forget('${s['id']}');
    }
    await store.forgetAccount();
    user = const {};
    shops = const [];
    unlockOn = false;
    pinOn = false;
    offerUnlock = false;
    notice = message;
    _go(Stage.signedOut);
  }

  void _ended() {
    if (_inside || stage == Stage.locked) _signedOutLocally(t('Please sign in again.'));
  }

  void _mustUpdate() => _go(Stage.update);

  bool get _inside => stage == Stage.signedIn || stage == Stage.owner || stage == Stage.choose;

  void _go(Stage next) {
    stage = next;
    notifyListeners();
  }

  @override
  void dispose() {
    WidgetsBinding.instance.removeObserver(this);
    books?.dispose();
    super.dispose();
  }
}

/// Makes the session reachable from any screen.
class SessionScope extends InheritedNotifier<Session> {
  const SessionScope({super.key, required Session session, required super.child}) : super(notifier: session);

  /// The session, with this widget redrawn when the session or the open shop's books change, so a sale, a stock in or a
  /// sync shows on every screen at once.
  static Session of(BuildContext context) {
    context.dependOnInheritedWidgetOfExactType<BooksScope>();
    return context.dependOnInheritedWidgetOfExactType<SessionScope>()!.notifier!;
  }

  static Session read(BuildContext context) => context.getInheritedWidgetOfExactType<SessionScope>()!.notifier!;
}

/// Carries the open shop's books so screens redraw when they change. It sits above the navigator, so pushed pages such as
/// Stock in and the stock card follow the same changes as the tabs.
class BooksScope extends InheritedNotifier<Books> {
  const BooksScope({super.key, required Books? books, required super.child}) : super(notifier: books);
}
