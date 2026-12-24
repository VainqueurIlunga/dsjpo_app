import 'catalog.dart';

export 'catalog.dart' show ShowcaseView;

/// Vitrine 3D (`GET catalog/showcase/`) : looks, portant et pièces en apesanteur.
/// Les mêmes données alimentent la page « La vitrine » du site.

List<T> _list<T>(Object? value, T Function(Json) parse) =>
    (value as List? ?? const []).map((e) => parse(e as Json)).toList();

class ShowcaseProduct extends ProductSummary {
  const ShowcaseProduct({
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
    this.views = const [],
  });

  factory ShowcaseProduct.fromJson(Json json) {
    final s = ProductSummary.fromJson(json);
    return ShowcaseProduct(
      id: s.id,
      name: s.name,
      slug: s.slug,
      category: s.category,
      price: s.price,
      originalPrice: s.originalPrice,
      inStock: s.inStock,
      isFeatured: s.isFeatured,
      image: s.image,
      colors: s.colors,
      views: _list(json['views'], ShowcaseView.fromJson),
    );
  }

  final List<ShowcaseView> views;

  /// Vue du coloris demandé, sinon la première.
  ShowcaseView viewFor(ColorOption? color) =>
      views.firstWhere((v) => v.color == color, orElse: () => views.first);

  /// Vignette : la pièce détourée si elle existe, sinon la photo du catalogue.
  String? get thumbnail => views.isNotEmpty ? views.first.front : image;
}

/// Une pièce de la vitrine dans un coloris donné (un cintre, un objet flottant).
typedef ShowcasePiece = ({ShowcaseProduct product, ShowcaseView view});

List<ShowcasePiece> piecesOf(List<ShowcaseProduct> products) =>
    [for (final p in products) for (final v in p.views) (product: p, view: v)];

class Look {
  const Look({required this.id, required this.name, required this.image, this.products = const []});

  factory Look.fromJson(Json json) => Look(
        id: json['id'] as int,
        name: json['name'] as String,
        image: json['image'] as String,
        products: _list(json['products'], ShowcaseProduct.fromJson),
      );

  final int id;
  final String name;

  /// Silhouette détourée.
  final String image;
  final List<ShowcaseProduct> products;
}

class Showcase {
  const Showcase({this.looks = const [], this.rack = const [], this.floating = const []});

  factory Showcase.fromJson(Json json) => Showcase(
        looks: _list(json['looks'], Look.fromJson),
        rack: _list(json['rack'], ShowcaseProduct.fromJson),
        floating: _list(json['floating'], ShowcaseProduct.fromJson),
      );

  final List<Look> looks;
  final List<ShowcaseProduct> rack;
  final List<ShowcaseProduct> floating;

  bool get isEmpty => looks.isEmpty && rack.isEmpty && floating.isEmpty;
}
