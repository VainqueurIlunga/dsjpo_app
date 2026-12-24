import 'package:equatable/equatable.dart';

import '../../core/money.dart';
import 'catalog.dart';

class DeliveryZone extends Equatable {
  const DeliveryZone({required this.id, required this.city, required this.name, required this.fee, this.minDays = 1, this.maxDays = 3});

  factory DeliveryZone.fromJson(Json json) => DeliveryZone(
        id: json['id'] as int,
        city: json['city'] as String,
        name: json['name'] as String,
        fee: Money.fromJson(json['fee'] as Json),
        minDays: json['min_days'] as int? ?? 1,
        maxDays: json['max_days'] as int? ?? 3,
      );

  final int id;
  final String city;
  final String name;
  final Money fee;
  final int minDays;
  final int maxDays;

  String get label => '$name, $city';
  String get delay => minDays == maxDays ? '$minDays j' : '$minDays à $maxDays j';

  @override
  List<Object?> get props => [id];
}

class PickupPoint extends Equatable {
  const PickupPoint({required this.id, required this.name, required this.city, required this.address, this.phone = '', this.openingHours = ''});

  factory PickupPoint.fromJson(Json json) => PickupPoint(
        id: json['id'] as int,
        name: json['name'] as String,
        city: json['city'] as String,
        address: json['address'] as String,
        phone: json['phone'] as String? ?? '',
        openingHours: json['opening_hours'] as String? ?? '',
      );

  final int id;
  final String name;
  final String city;
  final String address;
  final String phone;
  final String openingHours;

  @override
  List<Object?> get props => [id];
}

class Address extends Equatable {
  const Address({
    required this.id,
    this.label = '',
    required this.fullName,
    required this.phone,
    required this.zoneId,
    this.zoneLabel = '',
    this.neighborhood = '',
    required this.street,
    this.landmark = '',
    this.latitude,
    this.longitude,
    this.isDefault = false,
  });

  factory Address.fromJson(Json json) => Address(
        id: json['id'] as int,
        label: json['label'] as String? ?? '',
        fullName: json['full_name'] as String,
        phone: json['phone'] as String,
        zoneId: json['zone'] as int,
        zoneLabel: json['zone_detail'] as String? ?? '',
        neighborhood: json['neighborhood'] as String? ?? '',
        street: json['street'] as String,
        landmark: json['landmark'] as String? ?? '',
        latitude: parseNum(json['latitude'])?.toDouble(),
        longitude: parseNum(json['longitude'])?.toDouble(),
        isDefault: json['is_default'] as bool? ?? false,
      );

  final int id;
  final String label;
  final String fullName;
  final String phone;
  final int zoneId;
  final String zoneLabel;
  final String neighborhood;
  final String street;
  final String landmark;
  final double? latitude;
  final double? longitude;
  final bool isDefault;

  bool get hasPosition => latitude != null && longitude != null;

  String get summary => [street, neighborhood, zoneLabel].where((s) => s.isNotEmpty).join(', ');

  @override
  List<Object?> get props => [id, isDefault, street, zoneId];
}
