import '../../core/api/api_client.dart';
import '../models/catalog.dart';
import '../models/order.dart';

class OrderRepository {
  OrderRepository(this._api);

  final ApiClient _api;

  Future<List<PaymentMethod>> paymentMethods(String currency) async =>
      (await _api.get('payments/methods/', query: {'currency': currency}) as List)
          .map((e) => PaymentMethod.fromJson(e as Json))
          .toList();

  Future<Quote> preview(CheckoutRequest request) async =>
      Quote.fromJson(await _api.post('orders/preview/', body: request.toJson()) as Json);

  Future<OrderDetail> place(CheckoutRequest request) async =>
      OrderDetail.fromJson(await _api.post('orders/', body: request.toJson()) as Json);

  Future<Paginated<OrderSummary>> orders({int page = 1}) async =>
      Paginated.fromJson(await _api.get('orders/', query: {'page': '$page'}) as Json, OrderSummary.fromJson);

  Future<OrderDetail> order(String reference) async =>
      OrderDetail.fromJson(await _api.get('orders/$reference/') as Json);

  Future<OrderDetail> cancel(String reference) async =>
      OrderDetail.fromJson(await _api.post('orders/$reference/cancel/') as Json);

  Future<OrderDetail> submitProof(
    String reference, {
    required String operator,
    required String transactionReference,
    required List<int> bytes,
    required String filename,
    String senderPhone = '',
  }) async =>
      OrderDetail.fromJson(await _api.postMultipart(
        'orders/$reference/payment-proof/',
        fields: {
          'operator': operator,
          'transaction_reference': transactionReference.trim(),
          if (senderPhone.trim().isNotEmpty) 'sender_phone': senderPhone.trim(),
        },
        fileField: 'image',
        bytes: bytes,
        filename: filename,
      ) as Json);

  Future<OrderDetail> pay(String reference, String method) async =>
      OrderDetail.fromJson(await _api.post('orders/$reference/pay/', body: {'payment_method': method}) as Json);
}
