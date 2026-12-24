import 'package:equatable/equatable.dart';

import '../../core/money.dart';
import 'catalog.dart';

enum DeliveryMethod { home, pickup }

class PaymentMethod extends Equatable {
  const PaymentMethod({required this.code, required this.label, this.description = '', this.online = true, this.currencies = const ['CDF', 'USD']});

  factory PaymentMethod.fromJson(Json json) => PaymentMethod(
        code: json['code'] as String,
        label: json['label'] as String,
        description: json['description'] as String? ?? '',
        online: json['online'] as bool? ?? true,
        currencies: (json['currencies'] as List? ?? const []).cast<String>(),
      );

  final String code;
  final String label;
  final String description;
  final bool online;
  final List<String> currencies;

  @override
  List<Object?> get props => [code];
}

/// Demande de devis / de commande (le serveur calcule tout).
class CheckoutRequest extends Equatable {
  const CheckoutRequest({
    required this.deliveryMethod,
    this.addressId,
    this.pickupPointId,
    this.recipientName,
    this.recipientPhone,
    this.currency = 'CDF',
    this.coupon,
    this.note,
    this.paymentMethod,
  });

  final DeliveryMethod deliveryMethod;
  final int? addressId;
  final int? pickupPointId;
  final String? recipientName;
  final String? recipientPhone;
  final String currency;
  final String? coupon;
  final String? note;
  final String? paymentMethod;

  Json toJson() => {
        'delivery_method': deliveryMethod.name,
        if (addressId != null) 'address': addressId,
        if (pickupPointId != null) 'pickup_point': pickupPointId,
        if (recipientName?.isNotEmpty ?? false) 'recipient_name': recipientName,
        if (recipientPhone?.isNotEmpty ?? false) 'recipient_phone': recipientPhone,
        'currency': currency,
        if (coupon?.isNotEmpty ?? false) 'coupon': coupon,
        if (note?.isNotEmpty ?? false) 'note': note,
        if (paymentMethod != null) 'payment_method': paymentMethod,
      };

  @override
  List<Object?> get props => [toJson().toString()];
}

class Quote extends Equatable {
  const Quote({required this.subtotal, required this.discount, required this.shippingFee, required this.total, required this.amountDue, this.exchangeRate});

  factory Quote.fromJson(Json json) => Quote(
        subtotal: Money.fromJson(json['subtotal'] as Json),
        discount: Money.fromJson(json['discount'] as Json),
        shippingFee: Money.fromJson(json['shipping_fee'] as Json),
        total: Money.fromJson(json['total'] as Json),
        amountDue: Money.fromJson(json['amount_due'] as Json),
        exchangeRate: parseNum(json['exchange_rate']),
      );

  final Money subtotal;
  final Money discount;
  final Money shippingFee;
  final Money total;
  final Money amountDue;
  final num? exchangeRate;

  @override
  List<Object?> get props => [subtotal, discount, shippingFee, total, amountDue];
}

class OrderLine {
  const OrderLine({required this.productName, this.variantLabel = '', required this.sku, required this.quantity, required this.unitPrice, this.originalUnitPrice, required this.lineTotal});

  factory OrderLine.fromJson(Json json) => OrderLine(
        productName: json['product_name'] as String,
        variantLabel: json['variant_label'] as String? ?? '',
        sku: json['sku'] as String,
        quantity: json['quantity'] as int,
        unitPrice: Money.fromJson(json['unit_price'] as Json),
        originalUnitPrice: Money.maybe(json['original_unit_price']),
        lineTotal: Money.fromJson(json['line_total'] as Json),
      );

  final String productName;
  final String variantLabel;
  final String sku;
  final int quantity;
  final Money unitPrice;
  final Money? originalUnitPrice;
  final Money lineTotal;
}

/// Numéro Mobile Money DSJPO sur lequel envoyer un paiement.
class MobileMoneyAccount {
  const MobileMoneyAccount({required this.operator, required this.operatorLabel, required this.number, required this.accountName});

  factory MobileMoneyAccount.fromJson(Json json) => MobileMoneyAccount(
        operator: json['operator'] as String,
        operatorLabel: json['operator_label'] as String,
        number: json['number'] as String,
        accountName: json['account_name'] as String? ?? '',
      );

  final String operator;
  final String operatorLabel;
  final String number;
  final String accountName;
}

/// Capture de paiement envoyée par le client et vérifiée par l'équipe.
class PaymentProof {
  const PaymentProof({required this.status, required this.statusLabel, this.rejectionReason = ''});

  factory PaymentProof.fromJson(Json json) => PaymentProof(
        status: json['status'] as String,
        statusLabel: json['status_label'] as String,
        rejectionReason: json['rejection_reason'] as String? ?? '',
      );

  final String status;
  final String statusLabel;
  final String rejectionReason;

  bool get inReview => status == 'submitted';
  bool get rejected => status == 'rejected';
}

/// Opérateurs proposés pour la preuve de paiement (mêmes codes que l'API).
const mobileMoneyOperators = {
  'mpesa': 'M-Pesa (Vodacom)',
  'airtel': 'Airtel Money',
  'orange': 'Orange Money',
  'afrimoney': 'Afrimoney (Africell)',
};

class Payment {
  const Payment({
    required this.reference,
    required this.method,
    required this.methodLabel,
    required this.status,
    required this.statusLabel,
    required this.amount,
    this.checkoutUrl = '',
    this.instructions = '',
    this.failureReason = '',
    this.requiresProof = false,
    this.accounts = const [],
    this.latestProof,
  });

  factory Payment.fromJson(Json json) => Payment(
        reference: json['reference'] as String,
        method: json['method'] as String,
        methodLabel: json['method_label'] as String,
        status: json['status'] as String,
        statusLabel: json['status_label'] as String,
        amount: Money.fromJson(json['amount'] as Json),
        checkoutUrl: json['checkout_url'] as String? ?? '',
        instructions: json['instructions'] as String? ?? '',
        failureReason: json['failure_reason'] as String? ?? '',
        requiresProof: json['requires_proof'] as bool? ?? false,
        accounts: (json['accounts'] as List? ?? const []).map((e) => MobileMoneyAccount.fromJson(e as Json)).toList(),
        latestProof: json['latest_proof'] == null ? null : PaymentProof.fromJson(json['latest_proof'] as Json),
      );

  final String reference;
  final String method;
  final String methodLabel;
  final String status;
  final String statusLabel;
  final Money amount;
  final String checkoutUrl;
  final String instructions;
  final String failureReason;
  final bool requiresProof;
  final List<MobileMoneyAccount> accounts;
  final PaymentProof? latestProof;

  bool get isPending => status == 'pending';

  /// Le client peut (ou doit à nouveau) envoyer une capture.
  bool get awaitsProof => requiresProof && isPending && !(latestProof?.inReview ?? false);
  bool get failed => status == 'failed' || status == 'cancelled';
}

class StatusStep {
  const StatusStep({required this.status, required this.label, required this.at});

  factory StatusStep.fromJson(Json json) => StatusStep(
        status: json['to_status'] as String,
        label: json['label'] as String,
        at: parseDate(json['created_at'])!,
      );

  final String status;
  final String label;
  final DateTime at;
}

class OrderSummary extends Equatable {
  const OrderSummary({required this.reference, required this.status, required this.statusLabel, required this.paymentStatus, required this.paymentStatusLabel, required this.total, required this.amountDue, required this.itemsCount, required this.createdAt});

  factory OrderSummary.fromJson(Json json) => OrderSummary(
        reference: json['reference'] as String,
        status: json['status'] as String,
        statusLabel: json['status_label'] as String,
        paymentStatus: json['payment_status'] as String,
        paymentStatusLabel: json['payment_status_label'] as String,
        total: Money.fromJson(json['total'] as Json),
        amountDue: Money.fromJson(json['amount_due'] as Json),
        itemsCount: json['items_count'] as int,
        createdAt: parseDate(json['created_at'])!,
      );

  final String reference;
  final String status;
  final String statusLabel;
  final String paymentStatus;
  final String paymentStatusLabel;
  final Money total;
  final Money amountDue;
  final int itemsCount;
  final DateTime createdAt;

  bool get isPaid => paymentStatus == 'paid';

  @override
  List<Object?> get props => [reference, status, paymentStatus];
}

class OrderDetail extends OrderSummary {
  const OrderDetail({
    required super.reference,
    required super.status,
    required super.statusLabel,
    required super.paymentStatus,
    required super.paymentStatusLabel,
    required super.total,
    required super.amountDue,
    required super.itemsCount,
    required super.createdAt,
    required this.lines,
    required this.subtotal,
    required this.discount,
    required this.shippingFee,
    required this.deliveryMethod,
    required this.deliveryMethodLabel,
    required this.recipientName,
    required this.recipientPhone,
    this.shippingAddress = '',
    this.shippingLandmark = '',
    this.canCancel = false,
    this.payments = const [],
    this.history = const [],
  });

  factory OrderDetail.fromJson(Json json) {
    final s = OrderSummary.fromJson(json);
    return OrderDetail(
      reference: s.reference,
      status: s.status,
      statusLabel: s.statusLabel,
      paymentStatus: s.paymentStatus,
      paymentStatusLabel: s.paymentStatusLabel,
      total: s.total,
      amountDue: s.amountDue,
      itemsCount: s.itemsCount,
      createdAt: s.createdAt,
      lines: (json['items'] as List).map((e) => OrderLine.fromJson(e as Json)).toList(),
      subtotal: Money.fromJson(json['subtotal'] as Json),
      discount: Money.fromJson(json['discount'] as Json),
      shippingFee: Money.fromJson(json['shipping_fee'] as Json),
      deliveryMethod: json['delivery_method'] == 'pickup' ? DeliveryMethod.pickup : DeliveryMethod.home,
      deliveryMethodLabel: json['delivery_method_label'] as String,
      recipientName: json['recipient_name'] as String,
      recipientPhone: json['recipient_phone'] as String,
      shippingAddress: json['shipping_address'] as String? ?? '',
      shippingLandmark: json['shipping_landmark'] as String? ?? '',
      canCancel: json['can_cancel'] as bool? ?? false,
      payments: (json['payments'] as List? ?? const []).map((e) => Payment.fromJson(e as Json)).toList(),
      history: (json['history'] as List? ?? const []).map((e) => StatusStep.fromJson(e as Json)).toList(),
    );
  }

  final List<OrderLine> lines;
  final Money subtotal;
  final Money discount;
  final Money shippingFee;
  final DeliveryMethod deliveryMethod;
  final String deliveryMethodLabel;
  final String recipientName;
  final String recipientPhone;
  final String shippingAddress;
  final String shippingLandmark;
  final bool canCancel;
  final List<Payment> payments;
  final List<StatusStep> history;

  Payment? get latestPayment => payments.isEmpty ? null : payments.first;

  /// Commande en attente dont le dernier paiement en ligne a échoué : on peut réessayer.
  bool get canRetryPayment =>
      status == 'pending' && paymentStatus == 'unpaid' && (latestPayment == null || latestPayment!.failed);

  bool get awaitsProof => status == 'pending' && paymentStatus == 'unpaid' && (latestPayment?.awaitsProof ?? false);

  @override
  List<Object?> get props => [reference, status, paymentStatus, payments.length];
}
