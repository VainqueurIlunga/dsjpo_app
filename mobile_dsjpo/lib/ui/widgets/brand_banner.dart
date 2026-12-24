import 'package:flutter/material.dart';

import '../../utils/theme.dart';

/// Bannière de marque : l'un des rares endroits où apparaissent le dégradé
/// et la signature « De rien, je suis partie, j'ai osé. »
class BrandBanner extends StatelessWidget {
  const BrandBanner({super.key, required this.title, this.subtitle, this.onTap});

  final String title;
  final String? subtitle;
  final VoidCallback? onTap;

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return Material(
      borderRadius: BorderRadius.circular(20),
      clipBehavior: Clip.antiAlias,
      child: Ink(
        decoration: const BoxDecoration(gradient: AppColors.brandGradient),
        child: InkWell(
          onTap: onTap,
          child: Padding(
            padding: const EdgeInsets.fromLTRB(24, 24, 24, 22),
            child: Column(
              crossAxisAlignment: CrossAxisAlignment.start,
              children: [
                Text(title, style: text.headlineSmall?.copyWith(color: Colors.white, fontWeight: FontWeight.w800)),
                if (subtitle != null) ...[
                  const SizedBox(height: 6),
                  Text(subtitle!, style: text.bodyMedium?.copyWith(color: Colors.white.withValues(alpha: 0.92))),
                ],
                const SizedBox(height: 14),
                Text('DSJPO — De rien, je suis partie, j’ai osé.',
                    style: text.labelSmall?.copyWith(color: Colors.white.withValues(alpha: 0.85), fontStyle: FontStyle.italic)),
              ],
            ),
          ),
        ),
      ),
    );
  }
}
