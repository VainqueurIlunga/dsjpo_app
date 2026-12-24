import 'dart:convert';

import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_dsjpo/data/models/account.dart';
import 'package:mobile_dsjpo/data/models/cart.dart';
import 'package:mobile_dsjpo/data/models/catalog.dart';
import 'package:mobile_dsjpo/data/models/order.dart';
import 'package:mobile_dsjpo/data/models/shipping.dart';
import 'package:mobile_dsjpo/data/repositories/shipping_repository.dart';

import '../helpers.dart';

/// Chaque réponse réelle de l'API doit être comprise par l'application.
void main() {
  setUpAll(setUpLocale);

  test('catalogue', () {
    final categories = (fixtureJson('categories') as List).map((e) => Category.fromJson(e as Json)).toList();
    expect(categories.map((c) => c.name), containsAll(['Femme', 'Homme']));
    expect(categories.firstWhere((c) => c.slug == 'femme').children.single.slug, 'robes');

    final page = Paginated.fromJson(fixtureJson('products') as Json, ProductSummary.fromJson);
    expect(page.results, isNotEmpty);
    expect(page.results.first.price.currency, 'CDF');

    final promotions = (fixtureJson('promotions') as List).map((e) => Promotion.fromJson(e as Json));
    expect(promotions, isA<Iterable<Promotion>>());
  });

  test('fiche produit et choix de variante', () {
    final product = ProductDetail.fromJson(fixtureJson('product_detail') as Json);
    expect(product.name, 'Robe Audace');
    expect(product.breadcrumb.map((c) => c.slug), ['femme', 'robes']);
    expect(product.needsSize && product.needsColor, isTrue);
    final variant = product.variantFor(size: product.sizes.first, color: product.colors.first);
    expect(variant, isNotNull);
    expect(product.variantFor(), isNull);

    final usd = ProductDetail.fromJson(fixtureJson('product_detail_usd') as Json);
    expect(usd.price.currency, 'USD');
  });

  test('panier, livraison, paiement', () {
    final cart = Cart.fromJson(fixtureJson('cart') as Json);
    expect(cart.lines, isNotEmpty);
    expect(cart.subtotal.amount, greaterThan(0));
    expect(cart.lines.first.variantLabel, isNotEmpty);

    expect((fixtureJson('zones') as List).map((e) => DeliveryZone.fromJson(e as Json)).first.fee.currency, 'CDF');
    expect((fixtureJson('pickup_points') as List).map((e) => PickupPoint.fromJson(e as Json)), isNotEmpty);
    final addresses = (fixtureJson('addresses') as List).map((e) => Address.fromJson(e as Json)).toList();
    expect(addresses.first.summary, contains('Lubumbashi'));
    final located = addresses.firstWhere((a) => a.hasPosition);
    expect(located.latitude, closeTo(-11.6647, 1e-6));
    expect(located.longitude, closeTo(27.4794, 1e-6));
    expect(addresses.where((a) => !a.hasPosition), isNotEmpty, reason: 'la position reste facultative');
    expect((fixtureJson('payment_methods') as List).map((e) => PaymentMethod.fromJson(e as Json)).first.code, 'cash_on_delivery');
    expect(User.fromJson(fixtureJson('me') as Json).email, 'demo.cliente@example.com');
  });

  test('devis en dollars et commande', () {
    final quote = Quote.fromJson(fixtureJson('quote') as Json);
    expect(quote.amountDue.currency, 'USD');
    expect(quote.exchangeRate, 2800);

    final order = OrderDetail.fromJson(fixtureJson('order_detail') as Json);
    expect(order.reference, startsWith('DSJ-'));
    expect(order.status, 'confirmed');
    expect(order.latestPayment?.method, 'cash_on_delivery');
    expect(order.canCancel, isTrue);
    expect(order.history.first.status, 'pending');

    final orders = Paginated.fromJson(fixtureJson('orders') as Json, OrderSummary.fromJson);
    expect(orders.results.first.reference, order.reference);
  });

  test('une nouvelle adresse envoie sa position GPS (6 décimales) seulement si elle existe', () async {
    final first = jsonEncode((fixtureJson('addresses') as List).first);
    final backend = FakeBackend({'POST /shipping/addresses/': (_) => jsonResponse(first, 201)});
    final repo = ShippingRepository(backend.api(access: 'A', refresh: 'R'));
    await repo.createAddress(fullName: 'A', phone: '+243812345678', zoneId: 1, street: 'Av. 1', latitude: -11.6647001, longitude: 27.4794);
    expect(backend.requests.last.body, contains('"latitude":"-11.664700"'));
    expect(backend.requests.last.body, contains('"longitude":"27.479400"'));
    await repo.createAddress(fullName: 'A', phone: '+243812345678', zoneId: 1, street: 'Av. 1');
    expect(backend.requests.last.body, isNot(contains('latitude')));
  });
}
