import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:go_router/go_router.dart';

import '../../cubits/preferences/preferences_cubit.dart';
import '../../utils/theme.dart';
import '../widgets/brand_wordmark.dart';

/// Accueil de marque, affiché au premier lancement.
class WelcomePage extends StatelessWidget {
  const WelcomePage({super.key});

  static const signature = 'De rien, je suis partie, j’ai osé.';

  void _start(BuildContext context, String location) {
    context.read<PreferencesCubit>().markWelcomeSeen();
    context.go(location);
  }

  @override
  Widget build(BuildContext context) {
    final text = Theme.of(context).textTheme;
    return AnnotatedRegion<SystemUiOverlayStyle>(
      value: SystemUiOverlayStyle.light,
      child: Scaffold(
        body: DecoratedBox(
          decoration: const BoxDecoration(gradient: AppColors.heroGradient),
          child: SafeArea(
            child: Padding(
              padding: const EdgeInsets.fromLTRB(28, 24, 28, 24),
              child: Column(
                crossAxisAlignment: CrossAxisAlignment.stretch,
                children: [
                  const Spacer(flex: 3),
                  const Center(child: BrandWordmark(size: 46, color: Colors.white)),
                  const SizedBox(height: 28),
                  Text(
                    signature,
                    textAlign: TextAlign.center,
                    style: text.titleMedium?.copyWith(color: Colors.white.withValues(alpha: 0.85), fontStyle: FontStyle.italic, fontWeight: FontWeight.w500),
                  ),
                  const Spacer(flex: 2),
                  Text(
                    'Mode & accessoires pour celles et ceux qui osent.',
                    textAlign: TextAlign.center,
                    style: text.bodyLarge?.copyWith(color: Colors.white.withValues(alpha: 0.7)),
                  ),
                  const SizedBox(height: 28),
                  FilledButton(onPressed: () => _start(context, '/shop'), child: const Text('Commencer')),
                  const SizedBox(height: 8),
                  TextButton(
                    style: TextButton.styleFrom(foregroundColor: Colors.white),
                    onPressed: () => _start(context, '/login?from=/shop'),
                    child: const Text('Déjà cliente ou client ? Se connecter'),
                  ),
                ],
              ),
            ),
          ),
        ),
      ),
    );
  }
}
