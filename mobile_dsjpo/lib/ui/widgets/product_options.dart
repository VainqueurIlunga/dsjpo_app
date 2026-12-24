import 'package:flutter/material.dart';

import '../../data/models/catalog.dart';

/// Choix de couleur et de taille, partagés par la fiche produit et la vitrine 3D.

class OptionTitle extends StatelessWidget {
  const OptionTitle({super.key, required this.title, this.value});

  final String title;
  final String? value;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Text.rich(TextSpan(children: [
      TextSpan(text: title, style: theme.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w700)),
      if (value != null) TextSpan(text: '   $value', style: theme.textTheme.titleSmall?.copyWith(color: theme.colorScheme.onSurfaceVariant, fontWeight: FontWeight.w500)),
    ]));
  }
}

class ColorDot extends StatelessWidget {
  const ColorDot({super.key, required this.color, required this.selected, required this.available, required this.onTap});

  final ColorOption color;
  final bool selected;
  final bool available;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    return Semantics(
      button: true,
      selected: selected,
      label: '${color.name}${available ? '' : ', épuisé'}',
      child: GestureDetector(
        onTap: onTap,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          width: 46,
          height: 46,
          padding: const EdgeInsets.all(4),
          decoration: BoxDecoration(shape: BoxShape.circle, border: Border.all(color: selected ? scheme.primary : scheme.outlineVariant, width: selected ? 2 : 1)),
          child: Opacity(
            opacity: available ? 1 : 0.3,
            child: DecoratedBox(decoration: BoxDecoration(color: color.color, shape: BoxShape.circle, border: Border.all(color: Colors.black.withValues(alpha: 0.08)))),
          ),
        ),
      ),
    );
  }
}

class SizeBox extends StatelessWidget {
  const SizeBox({super.key, required this.label, required this.selected, required this.available, required this.onTap});

  final String label;
  final bool selected;
  final bool available;
  final VoidCallback onTap;

  @override
  Widget build(BuildContext context) {
    final scheme = Theme.of(context).colorScheme;
    final enabled = available || selected;
    return Semantics(
      button: true,
      selected: selected,
      enabled: enabled,
      label: 'Taille $label${available ? '' : ', épuisée'}',
      excludeSemantics: true,
      child: GestureDetector(
        onTap: enabled ? onTap : null,
        child: AnimatedContainer(
          duration: const Duration(milliseconds: 180),
          constraints: const BoxConstraints(minWidth: 58),
          height: 50,
          padding: const EdgeInsets.symmetric(horizontal: 14),
          alignment: Alignment.center,
          decoration: BoxDecoration(
            color: selected ? scheme.primary : scheme.surfaceContainer,
            borderRadius: BorderRadius.circular(14),
          ),
          child: Text(
            label,
            style: TextStyle(
              fontWeight: FontWeight.w700,
              color: selected ? scheme.onPrimary : (available ? scheme.onSurface : scheme.onSurfaceVariant.withValues(alpha: 0.5)),
              decoration: available ? null : TextDecoration.lineThrough,
            ),
          ),
        ),
      ),
    );
  }
}
