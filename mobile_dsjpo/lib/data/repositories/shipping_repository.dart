import '../../core/api/api_client.dart';
import '../models/catalog.dart';
import '../models/shipping.dart';

class ShippingRepository {
  ShippingRepository(this._api);

  final ApiClient _api;

  Future<List<DeliveryZone>> zones() async =>
      (await _api.get('shipping/zones/') as List).map((e) => DeliveryZone.fromJson(e as Json)).toList();

  Future<List<PickupPoint>> pickupPoints() async =>
      (await _api.get('shipping/pickup-points/') as List).map((e) => PickupPoint.fromJson(e as Json)).toList();

  Future<List<Address>> addresses() async =>
      (await _api.get('shipping/addresses/') as List).map((e) => Address.fromJson(e as Json)).toList();

  Future<Address> createAddress({
    required String fullName,
    required String phone,
    required int zoneId,
    required String street,
    String neighborhood = '',
    String landmark = '',
    String label = '',
    bool isDefault = false,
    double? latitude,
    double? longitude,
  }) async =>
      Address.fromJson(await _api.post('shipping/addresses/', body: {
        'full_name': fullName.trim(),
        'phone': phone.trim(),
        'zone': zoneId,
        'street': street.trim(),
        'neighborhood': neighborhood.trim(),
        'landmark': landmark.trim(),
        'label': label.trim(),
        'is_default': isDefault,
        // Six décimales ≈ 10 cm : largement assez pour trouver une porte.
        if (latitude != null && longitude != null) ...{
          'latitude': latitude.toStringAsFixed(6),
          'longitude': longitude.toStringAsFixed(6),
        },
      }) as Json);

  Future<void> deleteAddress(int id) => _api.delete('shipping/addresses/$id/');
}
