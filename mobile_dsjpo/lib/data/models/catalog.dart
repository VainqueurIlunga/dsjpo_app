import 'package:equatable/equatable.dart';
import 'package:flutter/painting.dart';

import '../../core/money.dart';

typedef Json = Map<String, dynamic>;

List<T> _list<T>(Object? value, T Function(Json) parse) =>
    (value as List? ?? const []).map((e) => parse(e as Json)).toList();

class CategorySummary extends Equatable {
  const CategorySummary({required this.id, required this.name, required this.slug});

  factory CategorySummary.fromJson(Json json) =>
      CategorySummary(id: json['id'] as int, name: json['name'] as String, slug: json['slug'] as String);

  final int id;
  final String name;
  final String slug;

  @override
  List<Object?> get props => [id, slug];
}

class Category extends CategorySummary {
  const Category({
    required super.id,
    required super.name,
    required super.slug,
    this.description = '',
    this.image,
    this.children = const [],
    this.breadcrumb = const [],
  });

  factory Category.fromJson(Json json) => Category(
        id: json['id'] as int,
        name: json['name'] as String,
        slug: json['slug'] as String,
        description: json['description'] as String? ?? '',
        image: json['image'] as String?,
        children: _list(json['children'], Category.fromJson),
        breadcrumb: _list(json['breadcrumb'], CategorySummary.fromJson),
      );

  final String description;
  final String? image;
  final List<Category> children;
  final List<CategorySummary> breadcrumb;
}

class SizeOption extends Equatable {
  const SizeOption({required this.id, required this.name});

  factory SizeOption.fromJson(Json json) => SizeOption(id: json['id'] as int, name: json['name'] as String);

  final int id;
  final String name;

  @override
  List<Object?> get props => [id];
}

class ColorOption extends Equatable {
  const ColorOption({required this.id, required this.name, required this.hexCode});

  factory ColorOption.fromJson(Json json) =>
      ColorOption(id: json['id'] as int, name: json['name'] as String, hexCode: json['hex_code'] as String);

  final int id;
  final String name;
  final String hexCode;

  Color get color => Color(int.parse('FF${hexCode.substring(1)}', radix: 16));

  @override
  List<Object?> get props => [id];
}

class ProductSummary extends Equatable {
  const ProductSummary({
    required this.id,
    required this.name,
    required this.slug,
    required this.category,
    required this.price,
    this.originalPrice,
    required this.inStock,
    this.isFeatured = false,
    this.image,
    this.colors = const [],
  });

  factory ProductSummary.fromJson(Json json) => ProductSummary(
        id: json['id'] as int,
        name: json['name'] as String,
        slug: json['slug'] as String,
        category: CategorySummary.fromJson(json['category'] as Json),
        price: Money.fromJson(json['price'] as Json),
        originalPrice: Money.maybe(json['original_price']),
        inStock: json['in_stock'] as bool,
        isFeatured: json['is_featured'] as bool? ?? false,
        image: json['image'] as String?,
        colors: _list(json['colors'], ColorOption.fromJson),
      );

  final int id;
  final String name;
  final String slug;
  final CategorySummary category;
  final Money price;
  final Money? originalPrice;
  final bool inStock;
  final bool isFeatured;
  final String? image;
  final List<ColorOption> colors;

  bool get isDiscounted => originalPrice != null;

  @override
  List<Object?> get props => [id, price, inStock];
}

class ProductImage {
  const ProductImage({required this.url, this.altText = '', this.colorId});

  factory ProductImage.fromJson(Json json) => ProductImage(
        url: json['image'] as String,
        altText: json['alt_text'] as String? ?? '',
        colorId: json['color'] as int?,
      );

  final String url;
  final String altText;
  final int? colorId;
}

/// Vue 3D d'un coloris : photo détourée de face, et de dos si elle existe.
class ShowcaseView extends Equatable {
  const ShowcaseView({this.color, required this.front, this.back, this.tint});

  factory ShowcaseView.fromJson(Json json) {
    final tint = json['tint'] as String?;
    return ShowcaseView(
      color: json['color'] == null ? null : ColorOption.fromJson(json['color'] as Json),
      front: json['front'] as String,
      back: json['back'] as String?,
      tint: tint == null ? null : Color(int.parse('FF${tint.substring(1)}', radix: 16)),
    );
  }

  /// Null : la vue vaut pour toutes les couleurs.
  final ColorOption? color;
  final String front;
  final String? back;

  /// Coloris pas encore photographié : la photo d'un coloris clair est teintée de cette couleur.
  final Color? tint;

  /// Sans photo de dos, la pièce se balance de trois quarts au lieu de faire un tour complet.
  bool get canTurnAround => back != null;

  /// Aperçu (photo teintée) : à signaler au client.
  bool get isPreview => tint != null;

  @override
  List<Object?> get props => [color, front, back, tint];
}

class Variant extends Equatable {
  const Variant({
    required this.id,
    required this.sku,
    this.size,
    this.color,
    required this.price,
    this.originalPrice,
    required this.inStock,
  });

  factory Variant.fromJson(Json json) => Variant(
        id: json['id'] as int,
        sku: json['sku'] as String,
        size: json['size'] == null ? null : SizeOption.fromJson(json['size'] as Json),
        color: json['color'] == null ? null : ColorOption.fromJson(json['color'] as Json),
        price: Money.fromJson(json['price'] as Json),
        originalPrice: Money.maybe(json['original_price']),
        inStock: json['in_stock'] as bool,
      );

  final int id;
  final String sku;
  final SizeOption? size;
  final ColorOption? color;
  final Money price;
  final Money? originalPrice;
  final bool inStock;

  @override
  List<Object?> get props => [id, inStock, price];
}

class ProductDetail extends ProductSummary {
  const ProductDetail({
    required super.id,
    required super.name,
    required super.slug,
    required super.category,
    required super.price,
    super.originalPrice,
    required super.inStock,
    super.isFeatured,
    super.image,
    super.colors,
    this.description = '',
    this.breadcrumb = const [],
    this.images = const [],
    this.sizes = const [],
    this.variants = const [],
    this.views = const [],
  });

  factory ProductDetail.fromJson(Json json) {
    final summary = ProductSummary.fromJson(json);
    return ProductDetail(
      id: summary.id,
      name: summary.name,
      slug: summary.slug,
      category: summary.category,
      price: summary.price,
      originalPrice: summary.originalPrice,
      inStock: summary.inStock,
      isFeatured: summary.isFeatured,
      image: summary.image,
      colors: summary.colors,
      description: json['description'] as String? ?? '',
      breadcrumb: _list(json['breadcrumb'], CategorySummary.fromJson),
      images: _list(json['images'], ProductImage.fromJson),
      sizes: _list(json['sizes'], SizeOption.fromJson),
      variants: _list(json['variants'], Variant.fromJson),
      views: _list(json['views'], ShowcaseView.fromJson),
    );
  }

  final String description;
  final List<CategorySummary> breadcrumb;
  final List<ProductImage> images;
  final List<SizeOption> sizes;
  final List<Variant> variants;

  /// Vues 3D par coloris (vide si la pièce n'a pas de photo détourée).
  final List<ShowcaseView> views;

  /// Vue 3D du coloris choisi, sinon la première.
  ShowcaseView? viewFor(ColorOption? color) =>
      views.isEmpty ? null : views.firstWhere((v) => v.color == color, orElse: () => views.first);

  /// Variante correspondant au choix taille / couleur (null si incomplet ou inexistant).
  Variant? variantFor({SizeOption? size, ColorOption? color}) {
    for (final v in variants) {
      if (v.size == size && v.color == color) return v;
    }
    return null;
  }

  bool get needsSize => sizes.isNotEmpty;
  bool get needsColor => colors.isNotEmpty;
}

class Paginated<T> {
  const Paginated({required this.count, required this.results, this.next});

  factory Paginated.fromJson(Json json, T Function(Json) parse) => Paginated(
        count: json['count'] as int,
        next: json['next'] as String?,
        results: _list(json['results'], parse),
      );

  final int count;
  final String? next;
  final List<T> results;

  bool get hasMore => next != null;
}

class Promotion {
  const Promotion({required this.name, required this.percentOff, this.endsAt});

  factory Promotion.fromJson(Json json) => Promotion(
        name: json['name'] as String,
        percentOff: parseNum(json['percent_off']) ?? 0,
        endsAt: parseDate(json['ends_at']),
      );

  final String name;
  final num percentOff;
  final DateTime? endsAt;
}
