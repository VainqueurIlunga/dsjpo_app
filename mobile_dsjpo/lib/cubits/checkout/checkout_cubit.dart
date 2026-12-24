import 'package:equatable/equatable.dart';
import 'package:flutter_bloc/flutter_bloc.dart';

import '../../core/api/api_exception.dart';
import '../../data/models/order.dart';
import '../../data/models/shipping.dart';
import '../../data/repositories/order_repository.dart';
import '../../data/repositories/shipping_repository.dart';
import '../status.dart';

class CheckoutState extends Equatable {
  const CheckoutState({
    this.status = Status.initial,
    this.addresses = const [],
    this.pickupPoints = const [],
    this.paymentMethods = const [],
    this.deliveryMethod = DeliveryMethod.home,
    this.addressId,
    this.pickupPointId,
    this.recipientPhone = '',
    this.currency = 'CDF',
    this.paymentCode,
    this.coupon,
    this.couponError,
    this.quote,
    this.quoting = false,
    this.quoteError,
    this.placing = false,
    this.error,
  });

  final Status status;
  final List<Address> addresses;
  final List<PickupPoint> pickupPoints;
  final List<PaymentMethod> paymentMethods;
  final DeliveryMethod deliveryMethod;
  final int? addressId;
  final int? pickupPointId;
  final String recipientPhone;
  final String currency;
  final String? paymentCode;
  final String? coupon;
  final String? couponError;
  final Quote? quote;
  final bool quoting;
  final String? quoteError;
  final bool placing;
  final String? error;

  bool get deliveryChosen => deliveryMethod == DeliveryMethod.home ? addressId != null : pickupPointId != null;

  bool get canPlace => deliveryChosen && paymentCode != null && quote != null && !quoting && !placing;

  CheckoutRequest request({bool withPayment = false}) => CheckoutRequest(
        deliveryMethod: deliveryMethod,
        addressId: deliveryMethod == DeliveryMethod.home ? addressId : null,
        pickupPointId: deliveryMethod == DeliveryMethod.pickup ? pickupPointId : null,
        recipientPhone: deliveryMethod == DeliveryMethod.pickup ? recipientPhone : null,
        currency: currency,
        coupon: coupon,
        paymentMethod: withPayment ? paymentCode : null,
      );

  CheckoutState copyWith({
    Status? status,
    List<Address>? addresses,
    List<PickupPoint>? pickupPoints,
    List<PaymentMethod>? paymentMethods,
    DeliveryMethod? deliveryMethod,
    int? Function()? addressId,
    int? Function()? pickupPointId,
    String? recipientPhone,
    String? currency,
    String? Function()? paymentCode,
    String? Function()? coupon,
    String? Function()? couponError,
    Quote? Function()? quote,
    bool? quoting,
    String? Function()? quoteError,
    bool? placing,
    String? Function()? error,
  }) =>
      CheckoutState(
        status: status ?? this.status,
        addresses: addresses ?? this.addresses,
        pickupPoints: pickupPoints ?? this.pickupPoints,
        paymentMethods: paymentMethods ?? this.paymentMethods,
        deliveryMethod: deliveryMethod ?? this.deliveryMethod,
        addressId: addressId != null ? addressId() : this.addressId,
        pickupPointId: pickupPointId != null ? pickupPointId() : this.pickupPointId,
        recipientPhone: recipientPhone ?? this.recipientPhone,
        currency: currency ?? this.currency,
        paymentCode: paymentCode != null ? paymentCode() : this.paymentCode,
        coupon: coupon != null ? coupon() : this.coupon,
        couponError: couponError != null ? couponError() : this.couponError,
        quote: quote != null ? quote() : this.quote,
        quoting: quoting ?? this.quoting,
        quoteError: quoteError != null ? quoteError() : this.quoteError,
        placing: placing ?? this.placing,
        error: error != null ? error() : this.error,
      );

  @override
  List<Object?> get props => [status, addresses, pickupPoints, paymentMethods, deliveryMethod, addressId, pickupPointId, recipientPhone, currency, paymentCode, coupon, couponError, quote, quoting, quoteError, placing, error];
}

/// Passage de commande. Chaque choix redemande un devis au serveur :
/// les montants affichés sont exactement ceux qui seront facturés.
class CheckoutCubit extends Cubit<CheckoutState> {
  CheckoutCubit(this._orders, this._shipping, {String currency = 'CDF', String recipientPhone = ''})
      : super(CheckoutState(currency: currency, recipientPhone: recipientPhone));

  final OrderRepository _orders;
  final ShippingRepository _shipping;

  Future<void> load() async {
    emit(state.copyWith(status: Status.loading, error: () => null));
    try {
      final results = await Future.wait([
        _shipping.addresses(),
        _shipping.pickupPoints(),
        _orders.paymentMethods(state.currency),
      ]);
      final addresses = results[0] as List<Address>;
      final points = results[1] as List<PickupPoint>;
      final methods = results[2] as List<PaymentMethod>;
      final preferred = addresses.where((a) => a.isDefault).firstOrNull ?? addresses.firstOrNull;
      emit(state.copyWith(
        status: Status.ready,
        addresses: addresses,
        pickupPoints: points,
        paymentMethods: methods,
        addressId: () => state.addressId ?? preferred?.id,
        pickupPointId: () => state.pickupPointId ?? (points.length == 1 ? points.first.id : null),
        paymentCode: () => methods.any((m) => m.code == state.paymentCode) ? state.paymentCode : methods.firstOrNull?.code,
      ));
      await refreshQuote();
    } on ApiException catch (error) {
      emit(state.copyWith(status: Status.failure, error: () => error.message));
    }
  }

  /// Après l'ajout d'une adresse : recharge et sélectionne la nouvelle.
  Future<void> addressAdded(Address address) async {
    emit(state.copyWith(addresses: [...state.addresses, address], addressId: () => address.id, deliveryMethod: DeliveryMethod.home));
    await refreshQuote();
  }

  Future<void> setDeliveryMethod(DeliveryMethod method) async {
    emit(state.copyWith(deliveryMethod: method));
    await refreshQuote();
  }

  Future<void> selectAddress(int id) async {
    emit(state.copyWith(addressId: () => id));
    await refreshQuote();
  }

  Future<void> selectPickupPoint(int id) async {
    emit(state.copyWith(pickupPointId: () => id));
    await refreshQuote();
  }

  void setRecipientPhone(String phone) => emit(state.copyWith(recipientPhone: phone));

  void selectPayment(String code) => emit(state.copyWith(paymentCode: () => code));

  Future<void> setCurrency(String currency) async {
    emit(state.copyWith(currency: currency));
    try {
      final methods = await _orders.paymentMethods(currency);
      emit(state.copyWith(
        paymentMethods: methods,
        paymentCode: () => methods.any((m) => m.code == state.paymentCode) ? state.paymentCode : methods.firstOrNull?.code,
      ));
    } on ApiException catch (error) {
      emit(state.copyWith(error: () => error.message));
    }
    await refreshQuote();
  }

  Future<void> applyCoupon(String code) async {
    final previous = state.coupon;
    emit(state.copyWith(coupon: () => code.trim().toUpperCase(), couponError: () => null));
    final ok = await refreshQuote(couponCheck: true);
    if (!ok) emit(state.copyWith(coupon: () => previous));
  }

  Future<void> removeCoupon() async {
    emit(state.copyWith(coupon: () => null, couponError: () => null));
    await refreshQuote();
  }

  /// Redemande le devis. Retourne false si le serveur l'a refusé.
  Future<bool> refreshQuote({bool couponCheck = false}) async {
    if (!state.deliveryChosen) {
      emit(state.copyWith(quote: () => null, quoteError: () => null));
      return true;
    }
    emit(state.copyWith(quoting: true, quoteError: () => null));
    try {
      final quote = await _orders.preview(state.request());
      emit(state.copyWith(quote: () => quote, quoting: false));
      return true;
    } on ApiException catch (error) {
      final couponMessage = error.fieldError('coupon');
      if (couponCheck && couponMessage != null) {
        emit(state.copyWith(quoting: false, couponError: () => couponMessage));
      } else {
        emit(state.copyWith(quoting: false, quote: () => null, quoteError: () => error.message));
      }
      return false;
    }
  }

  /// Passe la commande ; renvoie la commande créée, ou null (message dans `error`).
  Future<OrderDetail?> place() async {
    if (!state.canPlace) return null;
    emit(state.copyWith(placing: true, error: () => null));
    try {
      final order = await _orders.place(state.request(withPayment: true));
      emit(state.copyWith(placing: false));
      return order;
    } on ApiException catch (error) {
      emit(state.copyWith(placing: false, error: () => error.message));
      return null;
    }
  }
}
