import 'package:flutter/gestures.dart';
import 'package:flutter/material.dart';
import 'package:url_launcher/url_launcher.dart';

import '../../core/config.dart';

/// Ouvre une page du site DSJPO (CGV, confidentialité…) dans le navigateur.
Future<void> openSitePage(String path) =>
    launchUrl(Uri.parse('${AppConfig.siteBaseUrl}$path'), mode: LaunchMode.externalApplication);

/// « En créant un compte, vous acceptez nos CGV et notre politique de confidentialité. »
class TermsConsent extends StatefulWidget {
  const TermsConsent({super.key});

  @override
  State<TermsConsent> createState() => _TermsConsentState();
}

class _TermsConsentState extends State<TermsConsent> {
  late final _terms = TapGestureRecognizer()..onTap = () => openSitePage('/cgv/');
  late final _privacy = TapGestureRecognizer()..onTap = () => openSitePage('/confidentialite/');

  @override
  void dispose() {
    _terms.dispose();
    _privacy.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final link = TextStyle(color: theme.colorScheme.primary, fontWeight: FontWeight.w600, decoration: TextDecoration.underline);
    return Text.rich(
      TextSpan(
        style: theme.textTheme.bodySmall?.copyWith(color: theme.colorScheme.onSurfaceVariant),
        children: [
          const TextSpan(text: 'En créant un compte, vous acceptez nos '),
          TextSpan(text: 'conditions générales de vente', style: link, recognizer: _terms),
          const TextSpan(text: ' et notre '),
          TextSpan(text: 'politique de confidentialité', style: link, recognizer: _privacy),
          const TextSpan(text: '.'),
        ],
      ),
    );
  }
}
