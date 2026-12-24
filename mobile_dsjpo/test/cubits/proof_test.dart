import 'package:flutter/material.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_dsjpo/app.dart';
import 'package:mobile_dsjpo/cubits/orders/orders_cubit.dart';
import 'package:mobile_dsjpo/data/models/catalog.dart';
import 'package:mobile_dsjpo/data/models/order.dart';
import 'package:mobile_dsjpo/data/repositories/order_repository.dart';
import 'package:shared_preferences/shared_preferences.dart';

import '../helpers.dart';

void main() {
  setUpAll(setUpLocale);

  test('commande Mobile Money : numéros DSJPO et preuve attendue', () {
    final order = OrderDetail.fromJson(fixtureJson('order_mobile_money') as Json);
    final payment = order.latestPayment!;
    expect(payment.requiresProof, isTrue);
    expect(payment.accounts.map((a) => a.operator), ['mpesa', 'airtel', 'orange']);
    expect(order.awaitsProof, isTrue);

    final submitted = OrderDetail.fromJson(fixtureJson('order_proof_submitted') as Json);
    expect(submitted.latestPayment!.latestProof!.inReview, isTrue);
    expect(submitted.awaitsProof, isFalse, reason: 'une preuve est déjà en vérification');
  });

  test('envoi de la preuve en formulaire multipart', () async {
    final reference = (fixtureJson('order_mobile_money') as Json)['reference'];
    final backend = FakeBackend({
      'POST /orders/$reference/payment-proof/': (_) => jsonResponse(fixture('order_proof_submitted')),
    });
    final cubit = OrderDetailCubit(OrderRepository(backend.api(access: 'A', refresh: 'R')),
        initial: OrderDetail.fromJson(fixtureJson('order_mobile_money') as Json));
    final ok = await cubit.submitProof(operator: 'mpesa', transactionReference: ' mp123456 ', bytes: [1, 2, 3], filename: 'capture.png');
    expect(ok, isTrue);
    expect(cubit.state.order!.latestPayment!.latestProof!.inReview, isTrue);
    final request = backend.requests.single;
    expect(request.headers['content-type'], startsWith('multipart/form-data'));
    expect(request.body, contains('name="transaction_reference"'));
    expect(request.body, contains('mp123456'));
    expect(request.body, contains('filename="capture.png"'));
    await cubit.close();
  });

  test('preuve refusée par le serveur : message affiché, pas de succès', () async {
    final reference = (fixtureJson('order_mobile_money') as Json)['reference'];
    final backend = FakeBackend({
      'POST /orders/$reference/payment-proof/': (_) => jsonResponse('{"transaction_reference": ["Cette référence de transaction a déjà été utilisée."]}', 400),
    });
    final cubit = OrderDetailCubit(OrderRepository(backend.api(access: 'A', refresh: 'R')),
        initial: OrderDetail.fromJson(fixtureJson('order_mobile_money') as Json));
    final ok = await cubit.submitProof(operator: 'mpesa', transactionReference: 'MP1', bytes: [1], filename: 'c.png');
    expect(ok, isFalse);
    expect(cubit.state.actionError, contains('déjà été utilisée'));
    await cubit.close();
  });

  testWidgets('la page de commande montre les numéros et le bouton d’envoi', (tester) async {
    tester.view.physicalSize = const Size(1080, 2340);
    tester.view.devicePixelRatio = 2.5;
    addTearDown(tester.view.reset);
    final reference = (fixtureJson('order_mobile_money') as Json)['reference'];
    final backend = FakeBackend({
      ...catalogRoutes(),
      'GET /auth/me/': (_) => jsonResponse(fixture('me')),
      'GET /cart/': (_) => jsonResponse(fixture('cart')),
      'GET /orders/$reference/': (_) => jsonResponse(fixture('order_mobile_money')),
    });
    SharedPreferences.setMockInitialValues({'welcome_seen': true});
    final prefs = await SharedPreferences.getInstance();
    await tester.pumpWidget(DsjpoApp(dependencies: AppDependencies(preferences: prefs, api: backend.api(access: 'A', refresh: 'R'))));
    await tester.pumpAndSettle();
    final router = tester.widget<MaterialApp>(find.byType(MaterialApp)).routerConfig!;
    (router as dynamic).go('/orders/$reference');
    await tester.pumpAndSettle();

    expect(find.text('+243810000001'), findsOneWidget);
    expect(find.byTooltip('Copier le numéro'), findsNWidgets(3));
    expect(find.text('Envoyer la capture du paiement'), findsOneWidget);
  });
}
