import 'package:flutter/material.dart';

import '../../utils/theme.dart';

/// Photo produit. Sans photo, un monogramme sobre aux couleurs de la marque
/// remplace l'image (plutôt qu'un bloc gris vide).
class ProductPhoto extends StatelessWidget {
  const ProductPhoto({super.key, required this.url, this.label = '', this.radius = 20, this.fit = BoxFit.cover});

  final String? url;

  /// Nom du produit : sert au monogramme quand il n'y a pas de photo.
  final String label;
  final double radius;
  final BoxFit fit;

  @override
  Widget build(BuildContext context) {
    final placeholder = _Monogram(label: label);
    // Photo détourée (PNG transparent, vitrine 3D) : posée en entier sur la tuile, jamais recadrée.
    final cutout = url != null && Uri.tryParse(url!)?.path.toLowerCase().endsWith('.png') == true;
    final image = url == null
        ? placeholder
        : Image.network(
            url!,
            fit: cutout ? BoxFit.contain : fit,
            errorBuilder: (_, _, _) => placeholder,
            frameBuilder: (_, child, frame, wasSync) => wasSync || frame != null
                ? child
                : Stack(fit: StackFit.expand, children: [placeholder, child]),
          );
    return ClipRRect(
      borderRadius: BorderRadius.circular(radius),
      child: cutout
          ? ColoredBox(
              color: Theme.of(context).brightness == Brightness.dark ? const Color(0xFFE9EDF5) : AppColors.tileLight,
              child: Padding(padding: const EdgeInsets.all(14), child: image),
            )
          : image,
    );
  }
}

class _Monogram extends StatelessWidget {
  const _Monogram({required this.label});

  final String label;

  String get _initials {
    final words = label.trim().split(RegExp(r'\s+')).where((w) => w.isNotEmpty).toList();
    if (words.isEmpty) return 'D';
    return words.take(2).map((w) => w[0].toUpperCase()).join();
  }

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final dark = Theme.of(context).brightness == Brightness.dark;
    return DecoratedBox(
      decoration: BoxDecoration(
        gradient: LinearGradient(
          begin: Alignment.topLeft,
          end: Alignment.bottomRight,
          colors: dark
              ? [AppColors.tileDark, const Color(0xFF1C2945)]
              : [const Color(0xFFF4F6FB), const Color(0xFFE4EAF6)],
        ),
      ),
      child: LayoutBuilder(
        builder: (context, constraints) {
          final size = constraints.biggest.shortestSide;
          return Stack(
            children: [
              Center(
                child: Text(
                  _initials,
                  style: TextStyle(
                    fontFamily: AppTheme.fontFamily,
                    fontSize: size * 0.34,
                    fontWeight: FontWeight.w800,
                    letterSpacing: size * 0.02,
                    color: scheme.primary.withValues(alpha: dark ? 0.35 : 0.16),
                  ),
                ),
              ),
              Positioned(
                left: 0,
                right: 0,
                bottom: size * 0.08,
                child: Text(
                  'DSJPO',
                  textAlign: TextAlign.center,
                  style: TextStyle(
                    fontFamily: AppTheme.fontFamily,
                    fontSize: (size * 0.055).clamp(8, 14),
                    fontWeight: FontWeight.w700,
                    letterSpacing: 3,
                    color: scheme.primary.withValues(alpha: dark ? 0.4 : 0.25),
                  ),
                ),
              ),
            ],
          );
        },
      ),
    );
  }
}
