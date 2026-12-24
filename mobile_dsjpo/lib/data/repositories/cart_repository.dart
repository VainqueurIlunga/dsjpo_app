import '../../core/api/api_client.dart';
import '../models/cart.dart';
import '../models/catalog.dart';

class CartRepository {
  CartRepository(this._api);

  final ApiClient _api;

  Future<Cart> cart() async => Cart.fromJson(await _api.get('cart/') as Json);

  Future<Cart> add(int variantId, {int quantity = 1}) async =>
      Cart.fromJson(await _api.post('cart/items/', body: {'variant': variantId, 'quantity': quantity}) as Json);

  Future<Cart> setQuantity(int lineId, int quantity) async =>
      Cart.fromJson(await _api.patch('cart/items/$lineId/', body: {'quantity': quantity}) as Json);

  Future<Cart> remove(int lineId) async => Cart.fromJson(await _api.delete('cart/items/$lineId/') as Json);
}
