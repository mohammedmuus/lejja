import 'package:material_ui/material_ui.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/api.dart';
import '../../core/format.dart';
import '../../core/i18n.dart';
import '../../core/session.dart';
import '../../core/widgets.dart';

/// Messages to the Lejja team, answered in the same place.
class HelpScreen extends StatefulWidget {
  const HelpScreen({super.key});

  @override
  State<HelpScreen> createState() => _HelpScreenState();
}

class _HelpScreenState extends State<HelpScreen> {
  List<Map<String, dynamic>> _tickets = [];
  final _subject = TextEditingController();
  final _text = TextEditingController();

  @override
  void initState() {
    super.initState();
    WidgetsBinding.instance.addPostFrameCallback((_) => _load());
  }

  @override
  void dispose() {
    _subject.dispose();
    _text.dispose();
    super.dispose();
  }

  Future<void> _load() async {
    try {
      final data = await SessionScope.read(context).api.get('/support/');
      setState(() => _tickets = (data['tickets'] as List? ?? const []).whereType<Map<String, dynamic>>().toList());
    } on ApiError catch (_) {}
  }

  @override
  Widget build(BuildContext context) {
    final session = SessionScope.of(context);
    final whatsapp = '${session.config['support_whatsapp'] ?? ''}';
    return SubPage(
      title: t('Help'),
      subtitle: t('Write to the Lejja team. We answer here.'),
      onRefresh: _load,
      children: [
        if (whatsapp.isNotEmpty)
          Padding(
            padding: const EdgeInsets.only(bottom: 12),
            child: SoftButton(label: 'WhatsApp', icon: Icons.chat_outlined, onTap: () => launchUrl(Uri.parse('https://wa.me/${whatsapp.replaceAll(RegExp(r'\D'), '')}'), mode: LaunchMode.externalApplication)),
          ),
        Section(
          title: t('New message'),
          child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            Field(label: t('About'), controller: _subject),
            Field(label: t('Message'), controller: _text, maxLines: 4),
            MainButton(
              label: t('Send message'),
              icon: Icons.send_rounded,
              onTap: () async {
                try {
                  await session.api.post('/support/new/', body: {'subject': _subject.text.trim(), 'text': _text.text.trim()});
                  _subject.clear();
                  _text.clear();
                  if (context.mounted) say(context, t('Sent. The Lejja team will answer here.'));
                  await _load();
                } on ApiError catch (e) {
                  if (context.mounted) say(context, e.message, error: true);
                }
              },
            ),
          ]),
        ),
        Section(
          title: t('Your messages'),
          child: _tickets.isEmpty
              ? Empty(t('No messages yet.'))
              : Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  for (final tk in _tickets) ...[
                    Text('${tk['subject']}', style: Theme.of(context).textTheme.titleMedium),
                    for (final m in (tk['messages'] as List? ?? const []).whereType<Map<String, dynamic>>())
                      Line(
                        lead: m['team'] == true ? const LejjaLogo(size: 30) : Avatar(initials(session.name)),
                        title: '${m['text']}',
                        subtitle: dayShort(parseTime(m['at']) ?? DateTime.now()),
                      ),
                    const SizedBox(height: 12),
                  ],
                ]),
        ),
      ],
    );
  }
}
