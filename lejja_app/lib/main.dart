import 'package:flutter/services.dart';
import 'package:material_ui/material_ui.dart';

import 'app.dart';
import 'core/i18n.dart';
import 'core/session.dart';
import 'core/shield.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  SystemChrome.setEnabledSystemUIMode(SystemUiMode.edgeToEdge);
  final session = Session();
  Shield.blocked.addListener(() {
    if (Shield.blocked.value != null) session.endLocally(t('Signed out to keep your shop safe.'));
  });
  runApp(LejjaApp(session: session));
  await Future.wait([Shield.start(), session.start()]);
}
