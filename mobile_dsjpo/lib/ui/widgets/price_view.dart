import 'package:flutter/material.dart';

import '../../core/money.dart';

/// Prix affiché tel que calculé par le serveur ; prix normal barré en cas de promotion.
class PriceView extends StatelessWidget {
  const PriceView({super.key, required this.price, this.original, this.large = false, this.prefix});

  final Money price;
  final Money? original;
  final bool large;
  final String? prefix;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    final base = large ? theme.textTheme.titleLarge : theme.textTheme.titleSmall;
    final discounted = original != null;
    return Wrap(
      spacing: 8,
      crossAxisAlignment: WrapCrossAlignment.center,
      children: [
        Text(
          '${prefix ?? ''}${price.format()}',
          style: base?.copyWith(
            fontWeight: FontWeight.w700,
            color: discounted ? theme.colorScheme.secondary : theme.colorScheme.onSurface,
          ),
        ),
        if (discounted)
          Text(
            original!.format(),
            style: (large ? theme.textTheme.bodyMedium : theme.textTheme.bodySmall)?.copyWith(
              decoration: TextDecoration.lineThrough,
              color: theme.colorScheme.onSurfaceVariant,
            ),
          ),
      ],
    );
  }
}
