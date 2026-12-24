import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_dsjpo/data/models/catalog.dart';
import 'package:mobile_dsjpo/data/models/showcase.dart';
import 'package:mobile_dsjpo/ui/widgets/turntable.dart';

import '../helpers.dart';
import 'app_test.dart' show pumpApp;

Future<TurntableState> pumpTurntable(WidgetTester tester, ShowcaseView view) async {
  await tester.pumpWidget(MediaQuery(
    data: const MediaQueryData(disableAnimations: true), // pas de rotation automatique : seul le doigt tourne
    child: MaterialApp(home: Scaffold(body: SizedBox(width: 400, height: 500, child: Turntable(view: view)))),
  ));
  return tester.state<TurntableState>(find.byType(Turntable));
}

void main() {
  setUpAll(setUpLocale);

  test('vitrine : pièces détourées par coloris, avec ou sans dos', () {
    final showcase = Showcase.fromJson(fixtureJson('showcase') as Json);
    expect(showcase.isEmpty, isFalse);
    final rack = piecesOf(showcase.rack);
    final floating = piecesOf(showcase.floating);
    expect(rack, isNotEmpty);
    expect(floating.length, greaterThanOrEqualTo(8), reason: 'une casquette flottante par coloris');
    expect(rack.every((p) => p.view.front.endsWith('.png')), isTrue);
    final cap = showcase.floating.firstWhere((p) => p.name.contains('Casquette'));
    expect(cap.views.map((v) => v.color?.name), contains('Orange'));
    expect(cap.viewFor(cap.views.last.color), same(cap.views.last));
    expect(showcase.looks.first.products, isNotEmpty);
  });

  testWidgets('plateau tournant : avec un dos, la pièce se retourne', (tester) async {
    final state = await pumpTurntable(tester, const ShowcaseView(front: 'http://test/face.png', back: 'http://test/dos.png'));
    expect(state.showsBack, isFalse);
    await tester.drag(find.byType(Turntable), const Offset(262, 0)); // ≈ 180°
    await tester.pump();
    expect(state.showsBack, isTrue);
  });

  testWidgets('plateau tournant : sans dos, jamais de face inversée', (tester) async {
    final state = await pumpTurntable(tester, const ShowcaseView(front: 'http://test/face.png'));
    await tester.drag(find.byType(Turntable), const Offset(400, 0));
    await tester.pump();
    expect(state.showsBack, isFalse);
    expect(state.angle, lessThanOrEqualTo(70 * 3.1416 / 180));
  });

  testWidgets('boutique → vitrine → pièce du portant au premier plan', (tester) async {
    final showcase = fixtureJson('showcase') as Json;
    final firstRack = (showcase['rack'] as List).first as Json;
    final backend = FakeBackend({
      ...catalogRoutes(),
      'GET /catalog/showcase/': (_) => jsonResponse(fixture('showcase')),
      'GET /catalog/products/${firstRack['slug']}/': (_) => jsonResponse(fixture('showcase_product')),
    });
    await pumpApp(tester, backend);

    final entry = find.bySemanticsLabel('La vitrine 3D : faites tourner les pièces');
    await tester.ensureVisible(entry);
    await tester.tap(entry);
    await tester.pumpAndSettle();
    expect(find.text('Looks'), findsOneWidget);
    expect(find.text('Portant'), findsOneWidget);
    expect(find.text('Apesanteur'), findsOneWidget);

    await tester.tap(find.text('Portant'));
    // Les cintres se balancent sans fin : on avance le temps au lieu d'attendre la fin des animations.
    for (var i = 0; i < 10; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    await tester.tap(find.bySemanticsLabel(RegExp('^${firstRack['name']}.*voir en 3D')).first);
    for (var i = 0; i < 15; i++) {
      await tester.pump(const Duration(milliseconds: 100));
    }
    expect(find.byType(Turntable), findsOneWidget);
    expect(find.text('Ajouter au panier'), findsOneWidget);
    expect(backend.calls, contains('GET /catalog/products/${firstRack['slug']}/'));
  });

  test('fiche produit : une vue 3D par coloris, aperçus teintés pour les coloris non photographiés', () {
    final tshirt = ProductDetail.fromJson(fixtureJson('product_tshirt') as Json);
    expect(tshirt.views.length, tshirt.colors.length, reason: 'chaque coloris vendu a sa vue');
    final noir = tshirt.colors.firstWhere((c) => c.name == 'Noir');
    final rouge = tshirt.colors.firstWhere((c) => c.name == 'Rouge');
    expect(tshirt.viewFor(noir)!.isPreview, isFalse, reason: 'le noir est photographié');
    final rougeView = tshirt.viewFor(rouge)!;
    expect(rougeView.isPreview, isTrue);
    expect(rougeView.tint, rouge.color);
    expect(rougeView.front, tshirt.viewFor(tshirt.colors.firstWhere((c) => c.name == 'Écru'))!.front, reason: 'teinte de la photo écru');
  });

  testWidgets('changement de coloris : demi-tour, puis la nouvelle couleur', (tester) async {
    const ecru = ShowcaseView(front: 'http://test/ecru.png');
    const rouge = ShowcaseView(front: 'http://test/ecru.png', tint: Color(0xFFC8102E));
    Future<void> show(ShowcaseView view) => tester.pumpWidget(MaterialApp(
          home: Scaffold(body: SizedBox(width: 400, height: 500, child: Turntable(view: view))),
        ));
    await show(ecru);
    final state = tester.state<TurntableState>(find.byType(Turntable));
    await show(rouge);
    await tester.pump(const Duration(milliseconds: 100));
    expect(state.shownView, ecru, reason: 'première moitié du demi-tour : ancienne couleur');
    await tester.pump(const Duration(milliseconds: 300));
    await tester.pump(const Duration(milliseconds: 200));
    expect(state.shownView, rouge);
    expect(find.text('APERÇU DU COLORIS'), findsOneWidget);
    await tester.pumpWidget(const SizedBox()); // arrête la rotation
  });
}
