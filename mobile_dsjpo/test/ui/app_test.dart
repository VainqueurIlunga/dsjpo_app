import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_dsjpo/app.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../helpers.dart';

Future<void> pumpApp(WidgetTester tester, FakeBackend backend, {bool loggedIn = false, bool welcomeSeen = true}) async {
  tester.view.physicalSize = const Size(1080, 2340);
  tester.view.devicePixelRatio = 2.5;
  addTearDown(tester.view.reset);
  SharedPreferences.setMockInitialValues({'welcome_seen': welcomeSeen});
  final prefs = await SharedPreferences.getInstance();
  final api = loggedIn ? backend.api(access: 'A', refresh: 'R') : backend.api();
  await tester.pumpWidget(DsjpoApp(dependencies: AppDependencies(preferences: prefs, api: api)));
  await tester.pumpAndSettle();
}

void main() {
  setUpAll(setUpLocale);

  testWidgets('premier lancement : accueil de marque puis boutique', (tester) async {
    await pumpApp(tester, FakeBackend(catalogRoutes()), welcomeSeen: false);
    expect(find.text('De rien, je suis partie, j’ai osé.'), findsOneWidget);

    await tester.tap(find.text('Commencer'));
    await tester.pumpAndSettle();
    expect(find.text('Trouvez la pièce\nqui vous ressemble.'), findsOneWidget);
    await tester.scrollUntilVisible(find.text('Nouveautés'), 300, scrollable: find.byType(Scrollable).first);
    expect(find.text('Nouveautés'), findsOneWidget);
    expect(find.text('Robe Audace'), findsWidgets);
    expect(find.text('Boutique'), findsOneWidget);
  });

  testWidgets('visiteur : ajouter au panier mène à la connexion', (tester) async {
    await pumpApp(tester, FakeBackend(catalogRoutes()));
    await tester.scrollUntilVisible(find.text('La sélection'), 300, scrollable: find.byType(Scrollable).first);
    final card = find.text('Robe Audace').first;
    await tester.ensureVisible(card);
    await tester.pumpAndSettle();
    await tester.tap(card);
    await tester.pumpAndSettle();
    expect(find.text('Choisissez une couleur'), findsOneWidget);

    final noir = find.bySemanticsLabel(RegExp('^Noir')).first;
    await tester.ensureVisible(noir);
    await tester.tap(noir);
    await tester.pumpAndSettle();
    expect(find.text('Choisissez une taille'), findsOneWidget);
    final sizeM = find.bySemanticsLabel('Taille M');
    await tester.ensureVisible(sizeM);
    await tester.pumpAndSettle();
    await tester.tap(sizeM);
    await tester.pumpAndSettle();

    await tester.tap(find.text('Ajouter au panier'));
    await tester.pumpAndSettle();
    expect(find.text('Bon retour'), findsOneWidget);
  });

  testWidgets('client connecté : panier, commande et confirmation', (tester) async {
    final backend = FakeBackend({
      ...catalogRoutes(),
      'GET /auth/me/': (_) => jsonResponse(fixture('me')),
      'GET /cart/': (_) => jsonResponse(fixture('cart')),
      'GET /shipping/addresses/': (_) => jsonResponse(fixture('addresses')),
      'GET /shipping/pickup-points/': (_) => jsonResponse(fixture('pickup_points')),
      'GET /payments/methods/': (_) => jsonResponse(fixture('payment_methods')),
      'POST /orders/preview/': (_) => jsonResponse(fixture('quote')),
      'POST /orders/': (_) => jsonResponse(fixture('order_detail'), 201),
    });
    await pumpApp(tester, backend, loggedIn: true);

    await tester.tap(find.text('Panier'));
    await tester.pumpAndSettle();
    expect(find.text('Robe Audace'), findsOneWidget);
    expect(find.textContaining('Sous-total'), findsOneWidget);

    await tester.tap(find.text('Commander'));
    await tester.pumpAndSettle();
    await tester.scrollUntilVisible(find.text('Récapitulatif'), 300, scrollable: find.descendant(of: find.byType(ListView), matching: find.byType(Scrollable)).first);
    await tester.pumpAndSettle();
    expect(find.text('Récapitulatif'), findsOneWidget);
    expect(find.textContaining('À payer en USD'), findsOneWidget, reason: 'montant en dollars fourni par le serveur');

    await tester.tap(find.textContaining('Confirmer'));
    await tester.pumpAndSettle();
    expect(find.text('Merci ! Votre commande est enregistrée.'), findsOneWidget);
    expect(backend.calls, contains('POST /orders/'));
  });

  testWidgets('le filtre « Disponibles » est lisible (texte ≠ fond)', (tester) async {
    await pumpApp(tester, FakeBackend(catalogRoutes()));
    await tester.scrollUntilVisible(find.text('Tout voir'), 300, scrollable: find.byType(Scrollable).first);
    await tester.pumpAndSettle();
    await tester.tap(find.text('Tout voir'));
    await tester.pumpAndSettle();
    final label = tester.widget<Text>(find.text('Disponibles'));
    final style = DefaultTextStyle.of(tester.element(find.text('Disponibles'))).style.merge(label.style);
    final background = Theme.of(tester.element(find.text('Disponibles'))).colorScheme.surface;
    expect(style.color, isNot(background));
    expect(style.color, Theme.of(tester.element(find.text('Disponibles'))).colorScheme.onSurface);
  });

  testWidgets('erreur réseau : message et bouton Réessayer', (tester) async {
    await pumpApp(tester, FakeBackend({}));
    expect(find.text('Réessayer'), findsOneWidget);
  });
}
