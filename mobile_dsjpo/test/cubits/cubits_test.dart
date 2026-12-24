import 'package:flutter_test/flutter_test.dart';
import 'package:mobile_dsjpo/cubits/catalog/product_detail_cubit.dart';
import 'package:mobile_dsjpo/cubits/checkout/checkout_cubit.dart';
import 'package:mobile_dsjpo/cubits/status.dart';
import 'package:mobile_dsjpo/data/models/catalog.dart';
import 'package:mobile_dsjpo/data/models/order.dart';
import 'package:mobile_dsjpo/data/repositories/order_repository.dart';
import 'package:mobile_dsjpo/data/repositories/shipping_repository.dart';

import '../helpers.dart';

void main() {
  setUpAll(setUpLocale);

  group('ProductDetailState', () {
    final product = ProductDetail.fromJson(fixtureJson('product_detail') as Json);

    test('pas de variante tant que le choix est incomplet', () {
      final state = ProductDetailState(status: Status.ready, product: product, size: product.sizes.first);
      expect(state.variant, isNull);
      final complete = ProductDetailState(status: Status.ready, product: product, size: product.sizes.first, color: product.colors.first);
      expect(complete.variant?.size, product.sizes.first);
    });

    test('une combinaison épuisée est signalée comme indisponible', () {
      final soldOut = product.variants.first;
      final modified = ProductDetail.fromJson(
        (fixtureJson('product_detail') as Json)
          ..['variants'] = [
            for (final v in (fixtureJson('product_detail') as Json)['variants'] as List)
              {...v as Json, if (v['id'] == soldOut.id) 'in_stock': false},
          ],
      );
      final state = ProductDetailState(status: Status.ready, product: modified, color: soldOut.color);
      expect(state.isSizeAvailable(soldOut.size!), isFalse);
    });
  });

  group('CheckoutCubit', () {
    late FakeBackend backend;
    late CheckoutCubit cubit;
    var couponValid = true;

    setUp(() {
      couponValid = true;
      backend = FakeBackend({
        'GET /shipping/addresses/': (_) => jsonResponse(fixture('addresses')),
        'GET /shipping/pickup-points/': (_) => jsonResponse(fixture('pickup_points')),
        'GET /payments/methods/': (_) => jsonResponse(fixture('payment_methods')),
        'POST /orders/preview/': (r) => r.body.contains('"coupon"') && !couponValid
            ? jsonResponse('{"coupon": ["Ce code promo n’existe pas ou n’est plus valable."]}', 400)
            : jsonResponse(fixture('quote')),
        'POST /orders/': (_) => jsonResponse(fixture('order_detail'), 201),
      });
      final api = backend.api(access: 'A', refresh: 'R');
      cubit = CheckoutCubit(OrderRepository(api), ShippingRepository(api));
    });

    tearDown(() => cubit.close());

    test('choisit l’adresse par défaut, le premier paiement et demande un devis', () async {
      await cubit.load();
      final state = cubit.state;
      expect(state.status, Status.ready);
      expect(state.addressId, isNotNull);
      expect(state.paymentCode, 'cash_on_delivery');
      expect(state.quote, isNotNull);
      expect(state.canPlace, isTrue);
      expect(backend.calls.where((c) => c == 'POST /orders/preview/'), hasLength(1));
    });

    test('un code promo refusé affiche l’erreur et n’est pas conservé', () async {
      await cubit.load();
      couponValid = false;
      await cubit.applyCoupon('nimporte');
      expect(cubit.state.couponError, contains('n’existe pas'));
      expect(cubit.state.coupon, isNull);
      expect(cubit.state.quote, isNotNull, reason: 'le devis précédent reste affiché');
    });

    test('un code promo accepté est envoyé en majuscules', () async {
      await cubit.load();
      await cubit.applyCoupon('osez10');
      expect(cubit.state.coupon, 'OSEZ10');
      expect(backend.requests.last.body, contains('"coupon":"OSEZ10"'));
    });

    test('passe la commande avec le moyen de paiement choisi', () async {
      await cubit.load();
      final order = await cubit.place();
      expect(order?.reference, startsWith('DSJ-'));
      final body = backend.requests.last.body;
      expect(body, contains('"payment_method":"cash_on_delivery"'));
      expect(body, contains('"delivery_method":"home"'));
    });

    test('le retrait ne demande pas d’adresse', () async {
      await cubit.load();
      await cubit.setDeliveryMethod(DeliveryMethod.pickup);
      expect(cubit.state.request().toJson().containsKey('address'), isFalse);
      expect(cubit.state.request().toJson()['pickup_point'], isNotNull);
    });
  });
}
