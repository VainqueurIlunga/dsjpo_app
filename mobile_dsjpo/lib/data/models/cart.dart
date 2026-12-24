import 'package:equatable/equatable.dart';

import '../../core/money.dart';
import 'catalog.dart';

class CartLine extends Equatable {
  const CartLine({
    required this.id,
    required this.variantId,
    required this.sku,
    required this.productName,
    required this.productSlug,
    this.image,
    this.size,
    this.color,
    required this.quantity,
    required this.unitPrice,
    this.originalUnitPrice,
    required this.lineTotal,
    this.issue,
  });

  factory CartLine.fromJson(Json json) {
    final product = json['product'] as Json;
    return CartLine(
      id: json['id'] as int,
      variantId: json['variant'] as int,
      sku: json['sku'] as String,
      productName: product['name'] as String,
      productSlug: product['slug'] as String,
      image: product['image'] as String?,
      size: json['size'] == null ? null : SizeOption.fromJson(json['size'] as Json),
      color: json['color'] == null ? null : ColorOption.fromJson(json['color'] as Json),
      quantity: json['quantity'] as int,
      unitPrice: Money.fromJson(json['unit_price'] as Json),
      originalUnitPrice: Money.maybe(json['original_unit_price']),
      lineTotal: Money.fromJson(json['line_total'] as Json),
      issue: json['issue'] as String?,
    );
  }

  final int id;
  final int variantId;
  final String sku;
  final String productName;
  final String productSlug;
  final String? image;
  final SizeOption? size;
  final ColorOption? color;
  final int quantity;
  final Money unitPrice;
  final Money? originalUnitPrice;
  final Money lineTotal;
  final String? issue;

  String get variantLabel => [size?.name, color?.name].whereType<String>().join(' · ');

  @override
  List<Object?> get props => [id, quantity, lineTotal, issue];
}

class Cart extends Equatable {
  const Cart({required this.lines, required this.itemsCount, required this.subtotal, required this.canCheckout});

  factory Cart.fromJson(Json json) => Cart(
        lines: (json['items'] as List).map((e) => CartLine.fromJson(e as Json)).toList(),
        itemsCount: json['items_count'] as int,
        subtotal: Money.fromJson(json['subtotal'] as Json),
        canCheckout: json['can_checkout'] as bool,
      );

  static const empty = Cart(lines: [], itemsCount: 0, subtotal: Money(0, 'CDF'), canCheckout: false);

  final List<CartLine> lines;
  final int itemsCount;
  final Money subtotal;
  final bool canCheckout;

  bool get isEmpty => lines.isEmpty;

  @override
  List<Object?> get props => [lines, itemsCount, subtotal, canCheckout];
}
