import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'core/i18n.dart';
import 'core/layout.dart';
import 'core/session.dart';
import 'core/shield.dart';
import 'core/theme.dart';
import 'features/auth/gate_screens.dart';
import 'features/auth/signin_screen.dart';
import 'features/owner/choose_shop_screen.dart';
import 'features/owner/owner_home.dart';
import 'features/shell/shell.dart';

final navigatorKey = GlobalKey<NavigatorState>();

class LejjaApp extends StatelessWidget {
  const LejjaApp({super.key, required this.session});

  final Session session;

  @override
  Widget build(BuildContext context) {
    return SessionScope(
      session: session,
      child: ListenableBuilder(
        listenable: Listenable.merge([Prefs.theme, Prefs.lang]),
        builder: (context, _) {
          final dark = Prefs.theme.value == ThemeMode.dark;
          SystemChrome.setSystemUIOverlayStyle(SystemUiOverlayStyle(
            statusBarColor: Colors.transparent,
            statusBarIconBrightness: dark ? Brightness.light : Brightness.dark,
            statusBarBrightness: dark ? Brightness.dark : Brightness.light,
            systemNavigationBarColor: Colors.transparent,
            systemNavigationBarIconBrightness: dark ? Brightness.light : Brightness.dark,
          ));
          return MaterialApp(
            title: 'Lejja',
            debugShowCheckedModeBanner: false,
            navigatorKey: navigatorKey,
            theme: AppTheme.light(),
            darkTheme: AppTheme.dark(),
            themeMode: Prefs.theme.value,
            builder: (context, child) => BooksScope(
              books: SessionScope.of(context).books,
              child: MediaQuery(
                data: MediaQuery.of(context).copyWith(textScaler: Layout.clampText(context)),
                child: child ?? const SizedBox.shrink(),
              ),
            ),
            home: ValueListenableBuilder<String?>(
              valueListenable: Shield.blocked,
              builder: (context, reason, gate) => reason == null ? gate! : BlockedScreen(reason: reason),
              child: const _Gate(),
            ),
          );
        },
      ),
    );
  }
}

/// Shows the right first screen for the session.
class _Gate extends StatefulWidget {
  const _Gate();

  @override
  State<_Gate> createState() => _GateState();
}

class _GateState extends State<_Gate> {
  Stage? _last;

  @override
  Widget build(BuildContext context) {
    final stage = SessionScope.of(context).stage;
    if (_last != null && _last != stage) {
      WidgetsBinding.instance.addPostFrameCallback((_) => navigatorKey.currentState?.popUntil((route) => route.isFirst));
    }
    _last = stage;
    final Widget screen = switch (stage) {
      Stage.starting => const StartingScreen(),
      Stage.offline => const OfflineScreen(),
      Stage.update => const UpdateScreen(),
      Stage.signedOut => const SecureView(child: SignInScreen()),
      Stage.locked => const SecureView(child: LockScreen()),
      Stage.owner => const OwnerHome(),
      Stage.choose => const ChooseShopScreen(),
      Stage.signedIn => const Shell(),
    };
    return AnimatedSwitcher(
      duration: const Duration(milliseconds: 650),
      switchInCurve: Curves.easeOutCubic,
      switchOutCurve: Curves.easeInCubic,
      layoutBuilder: (current, previous) => Stack(fit: StackFit.expand, children: [...previous, ?current]),
      transitionBuilder: (child, animation) => FadeTransition(
        opacity: animation,
        child: ScaleTransition(scale: Tween(begin: 1.03, end: 1.0).animate(animation), child: child),
      ),
      child: KeyedSubtree(key: ValueKey(stage), child: screen),
    );
  }
}
