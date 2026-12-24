import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_dsjpo/app.dart';
import 'package:mobile_dsjpo/core/config.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../helpers.dart';

Future<void> pumpApp(WidgetTester tester, FakeBackend backend, {bool loggedIn = false}) async {
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({'welcome_seen': true});
  final prefs = await SharedPreferences.getInstance();
  final api = loggedIn ? backend.api(access: 'A', refresh: 'R') : backend.api();
  await tester.pumpWidget(DsjpoApp(dependencies: AppDependencies(preferences: prefs, api: api)));
  await tester.pumpAndSettle();
}

void main() {
  setUpAll(setUpLocale);

  test('l’adresse du site est déduite de celle de l’API', () {
    expect(AppConfig.siteBaseUrl, isNot(endsWith('/api/v1')));
    expect(AppConfig.apiBaseUrl, startsWith(AppConfig.siteBaseUrl));
  });

  testWidgets('mot de passe oublié depuis l’écran de connexion', (tester) async {
    final backend = FakeBackend({
      ...catalogRoutes(),
      'POST /auth/password/reset/': (_) => jsonResponse('{"detail": "Si un compte existe avec cette adresse, un e-mail de réinitialisation vient d\'être envoyé."}', 202),
    });
    await pumpApp(tester, backend);
    await tester.tap(find.text('Compte'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Se connecter'));
    await tester.pumpAndSettle();
    await tester.tap(find.text('Mot de passe oublié ?'));
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextFormField), 'awa@example.com');
    await tester.tap(find.text('Recevoir le lien'));
    await tester.pumpAndSettle();
    expect(find.textContaining('Si un compte existe'), findsOneWidget);
    expect(backend.requests.last.body, contains('awa@example.com'));
  });

  testWidgets('supprimer son compte avec confirmation du mot de passe', (tester) async {
    var deleted = false;
    final backend = FakeBackend({
      ...catalogRoutes(),
      'GET /auth/me/': (_) => jsonResponse(fixture('me')),
      'GET /cart/': (_) => jsonResponse(fixture('cart')),
      'POST /auth/me/delete/': (r) {
        if (!r.body.contains('"password":"bon-mot-de-passe"')) return jsonResponse('{"password": ["Mot de passe incorrect."]}', 400);
        deleted = true;
        return jsonResponse('', 204);
      },
    });
    await pumpApp(tester, backend, loggedIn: true);
    await tester.tap(find.text('Compte'));
    await tester.pumpAndSettle();
    final delete = find.text('Supprimer mon compte');
    await tester.scrollUntilVisible(delete, 200, scrollable: find.byType(Scrollable).last);
    await tester.tap(delete);
    await tester.pumpAndSettle();

    await tester.enterText(find.byType(TextField).last, 'faux');
    await tester.tap(find.text('Supprimer définitivement'));
    await tester.pumpAndSettle();
    expect(find.text('Mot de passe incorrect.'), findsOneWidget);
    expect(deleted, isFalse);

    await tester.enterText(find.byType(TextField).last, 'bon-mot-de-passe');
    await tester.tap(find.text('Supprimer définitivement'));
    await tester.pumpAndSettle();
    expect(deleted, isTrue);
    expect(find.text('Se connecter'), findsOneWidget, reason: 'retour à l’état déconnecté');
  });
}
