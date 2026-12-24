import 'package:flutter/material.dart';

import '../../utils/theme.dart';

/// Nom de marque typographique, en attendant le fichier du logo officiel.
class BrandWordmark extends StatelessWidget {
  const BrandWordmark({super.key, this.size = 34, this.color, this.underline = true});

  final double size;
  final Color? color;
  final bool underline;

  @override
  Widget build(BuildContext context) {
    final theme = Theme.of(context);
    return Column(
      mainAxisSize: MainAxisSize.min,
      children: [
        Text(
          'DSJPO',
          style: TextStyle(
            fontFamily: AppTheme.fontFamily,
            fontSize: size,
            fontWeight: FontWeight.w800,
            letterSpacing: size * 0.28,
            color: color ?? theme.colorScheme.primary,
          ),
        ),
        if (underline) ...[
          SizedBox(height: size * 0.3),
          Container(
            width: size * 1.6,
            height: 3,
            decoration: BoxDecoration(gradient: AppColors.brandGradient, borderRadius: BorderRadius.circular(2)),
          ),
        ],
      ],
    );
  }
}
