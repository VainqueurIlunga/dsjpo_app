import 'package:flutter/material.dart';

import '../ui/widgets/motion.dart';

/// Palette DSJPO : le bleu domine, l'orange attire l'attention sur
/// l'essentiel, le dégradé bleu-orange reste rare.
abstract final class AppColors {
  static const Color blue = Color(0xFF1240A0);
  static const Color blueLight = Color(0xFF8DB0FF);
  static const Color orange = Color(0xFFF7931E);
  static const Color orangeLight = Color(0xFFFFAD52);
  static const Color navy = Color(0xFF0A1F44);
  static const Color ink = Color(0xFF0E1A33);
  static const Color darkSurface = Color(0xFF0B1220);

  /// Fonds des tuiles (photos, catégories) : un gris très légèrement bleuté.
  static const Color tileLight = Color(0xFFF3F5FA);
  static const Color tileDark = Color(0xFF151F33);

  /// Dégradé de marque — à utiliser avec parcimonie (accents, bannières).
  static const LinearGradient brandGradient = LinearGradient(colors: [blue, orange]);

  /// Fond des grandes bannières : bleu nuit profond, plus premium que le dégradé.
  static const LinearGradient heroGradient = LinearGradient(
    begin: Alignment.topLeft,
    end: Alignment.bottomRight,
    colors: [Color(0xFF0A1F44), Color(0xFF1240A0)],
  );
}

abstract final class AppTheme {
  static const fontFamily = 'Montserrat';

  static final ThemeData light = _build(
    ColorScheme.fromSeed(
      seedColor: AppColors.blue,
      primary: AppColors.blue,
      onPrimary: Colors.white,
      secondary: AppColors.orange,
      onSecondary: AppColors.navy,
      surface: Colors.white,
      onSurface: AppColors.ink,
      onSurfaceVariant: const Color(0xFF667089),
      surfaceContainer: AppColors.tileLight,
      surfaceContainerHigh: const Color(0xFFEDF0F7),
      surfaceContainerHighest: const Color(0xFFE6EAF3),
      outlineVariant: const Color(0xFFE3E7EF),
    ),
  );

  static final ThemeData dark = _build(
    ColorScheme.fromSeed(
      seedColor: AppColors.blue,
      brightness: Brightness.dark,
      primary: AppColors.blueLight,
      onPrimary: AppColors.navy,
      secondary: AppColors.orangeLight,
      onSecondary: AppColors.navy,
      surface: AppColors.darkSurface,
      surfaceContainer: AppColors.tileDark,
      surfaceContainerHigh: const Color(0xFF1A2540),
      surfaceContainerHighest: const Color(0xFF212D4A),
      outlineVariant: const Color(0xFF26324D),
    ),
  );

  static ThemeData _build(ColorScheme scheme) {
    final base = ThemeData(colorScheme: scheme, useMaterial3: true, fontFamily: fontFamily);
    final text = base.textTheme.apply(bodyColor: scheme.onSurface, displayColor: scheme.onSurface).copyWith(
          headlineLarge: base.textTheme.headlineLarge?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.5, height: 1.15),
          headlineMedium: base.textTheme.headlineMedium?.copyWith(fontWeight: FontWeight.w800, letterSpacing: -0.4, height: 1.2),
          headlineSmall: base.textTheme.headlineSmall?.copyWith(fontWeight: FontWeight.w700, letterSpacing: -0.3, height: 1.25),
          titleLarge: base.textTheme.titleLarge?.copyWith(fontWeight: FontWeight.w700, letterSpacing: -0.2),
          titleMedium: base.textTheme.titleMedium?.copyWith(fontWeight: FontWeight.w600),
          titleSmall: base.textTheme.titleSmall?.copyWith(fontWeight: FontWeight.w600),
          bodyLarge: base.textTheme.bodyLarge?.copyWith(height: 1.45),
          bodyMedium: base.textTheme.bodyMedium?.copyWith(height: 1.45),
          labelLarge: base.textTheme.labelLarge?.copyWith(fontWeight: FontWeight.w600, letterSpacing: 0.2),
        ).apply(bodyColor: scheme.onSurface, displayColor: scheme.onSurface);
    final radius = BorderRadius.circular(16);
    final pill = RoundedRectangleBorder(borderRadius: BorderRadius.circular(16));
    const padding = EdgeInsets.symmetric(horizontal: 28, vertical: 18);
    const label = TextStyle(fontFamily: fontFamily, fontSize: 15, fontWeight: FontWeight.w700, letterSpacing: 0.3);

    return base.copyWith(
      textTheme: text,
      pageTransitionsTheme: const PageTransitionsTheme(builders: {
        TargetPlatform.android: SoftPageTransitionsBuilder(),
        TargetPlatform.iOS: SoftPageTransitionsBuilder(),
      }),
      scaffoldBackgroundColor: scheme.surface,
      appBarTheme: AppBarTheme(
        backgroundColor: scheme.surface,
        foregroundColor: scheme.onSurface,
        surfaceTintColor: Colors.transparent,
        elevation: 0,
        scrolledUnderElevation: 0,
        centerTitle: true,
        titleTextStyle: text.titleMedium?.copyWith(fontWeight: FontWeight.w700),
      ),
      // Bouton plein = action principale de l'écran : orange, pour attirer l'œil.
      filledButtonTheme: FilledButtonThemeData(
        style: FilledButton.styleFrom(
          backgroundColor: scheme.secondary,
          foregroundColor: scheme.onSecondary,
          disabledBackgroundColor: scheme.onSurface.withValues(alpha: 0.08),
          disabledForegroundColor: scheme.onSurface.withValues(alpha: 0.4),
          shape: pill,
          padding: padding,
          textStyle: label,
          elevation: 0,
        ),
      ),
      // Bouton contour = actions secondaires : bleu, discret.
      outlinedButtonTheme: OutlinedButtonThemeData(
        style: OutlinedButton.styleFrom(
          foregroundColor: scheme.primary,
          side: BorderSide(color: scheme.primary.withValues(alpha: 0.5)),
          shape: pill,
          padding: padding,
          textStyle: label,
        ),
      ),
      textButtonTheme: TextButtonThemeData(
        style: TextButton.styleFrom(foregroundColor: scheme.primary, textStyle: label.copyWith(fontSize: 14)),
      ),
      cardTheme: CardThemeData(
        elevation: 0,
        margin: EdgeInsets.zero,
        color: scheme.surfaceContainer,
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(20)),
      ),
      inputDecorationTheme: InputDecorationTheme(
        filled: true,
        fillColor: scheme.surfaceContainer,
        border: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide.none),
        enabledBorder: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide.none),
        focusedBorder: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide(color: scheme.primary, width: 1.6)),
        errorBorder: OutlineInputBorder(borderRadius: radius, borderSide: BorderSide(color: scheme.error)),
        contentPadding: const EdgeInsets.symmetric(horizontal: 18, vertical: 16),
        hintStyle: TextStyle(color: scheme.onSurfaceVariant),
      ),
      chipTheme: base.chipTheme.copyWith(
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(999)),
        side: BorderSide(color: scheme.outlineVariant),
        // Couleur explicite : sans elle, le texte des puces devenait invisible.
        labelStyle: TextStyle(fontFamily: fontFamily, fontWeight: FontWeight.w600, color: scheme.onSurface),
      ),
      segmentedButtonTheme: SegmentedButtonThemeData(
        style: SegmentedButton.styleFrom(textStyle: const TextStyle(fontFamily: fontFamily, fontWeight: FontWeight.w600)),
      ),
      navigationBarTheme: NavigationBarThemeData(
        backgroundColor: scheme.surface,
        surfaceTintColor: Colors.transparent,
        indicatorColor: scheme.primary.withValues(alpha: 0.10),
        labelTextStyle: WidgetStatePropertyAll(text.labelSmall?.copyWith(fontWeight: FontWeight.w700, letterSpacing: 0.3)),
        elevation: 0,
        height: 70,
      ),
      snackBarTheme: SnackBarThemeData(
        behavior: SnackBarBehavior.floating,
        backgroundColor: AppColors.navy,
        contentTextStyle: const TextStyle(fontFamily: fontFamily, color: Colors.white, fontWeight: FontWeight.w500),
        actionTextColor: AppColors.orange,
        shape: RoundedRectangleBorder(borderRadius: radius),
      ),
      dividerTheme: DividerThemeData(color: scheme.outlineVariant, space: 1),
    );
  }
}
