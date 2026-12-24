import 'package:flutter/foundation.dart';

/// Adresse de l'API DSJPO.
///
/// Développement : le serveur local (10.0.2.2 depuis l'émulateur Android).
/// Publication : `flutter build appbundle --release --dart-define=API_URL=https://…/api/v1`.
class AppConfig {
  static const _fromEnvironment = String.fromEnvironment('API_URL');
  static const _siteFromEnvironment = String.fromEnvironment('SITE_URL');

  /// Centre des cartes : Lubumbashi.
  static const shopMapCenter = (latitude: -11.6647, longitude: 27.4794);

  static String get apiBaseUrl {
    if (_fromEnvironment.isNotEmpty) return _fromEnvironment;
    if (!kIsWeb && defaultTargetPlatform == TargetPlatform.android) {
      return 'http://10.0.2.2:8000/api/v1';
    }
    return 'http://127.0.0.1:8000/api/v1';
  }

  /// Site web (pages légales, suppression de compte) : déduit de l'API si SITE_URL n'est pas fourni.
  static String get siteBaseUrl {
    if (_siteFromEnvironment.isNotEmpty) return _siteFromEnvironment;
    return apiBaseUrl.replaceFirst(RegExp(r'/api/v1/?$'), '');
  }

  /// Une version publiée doit viser l'API en ligne, en HTTPS.
  static void ensureReleaseConfiguration() {
    if (!kReleaseMode) return;
    if (_fromEnvironment.isEmpty || !_fromEnvironment.startsWith('https://')) {
      throw StateError(
        'Version de publication sans API_URL en HTTPS. Construisez avec '
        '--dart-define=API_URL=https://<votre-serveur>/api/v1',
      );
    }
  }
}
