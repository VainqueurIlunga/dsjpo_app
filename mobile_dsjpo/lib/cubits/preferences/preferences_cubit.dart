import 'package:equatable/equatable.dart';
import 'package:flutter/material.dart';
import 'package:flutter_bloc/flutter_bloc.dart';
import 'package:shared_preferences/shared_preferences.dart';

class PreferencesState extends Equatable {
  const PreferencesState({this.themeMode = ThemeMode.light, this.currency = 'CDF', this.welcomeSeen = false});

  final ThemeMode themeMode;

  /// Monnaie d'affichage : CDF par défaut, USD si le client le souhaite.
  final String currency;
  final bool welcomeSeen;

  PreferencesState copyWith({ThemeMode? themeMode, String? currency, bool? welcomeSeen}) => PreferencesState(
        themeMode: themeMode ?? this.themeMode,
        currency: currency ?? this.currency,
        welcomeSeen: welcomeSeen ?? this.welcomeSeen,
      );

  @override
  List<Object?> get props => [themeMode, currency, welcomeSeen];
}

/// Préférences de l'appareil (thème, monnaie, écran d'accueil déjà vu).
class PreferencesCubit extends Cubit<PreferencesState> {
  PreferencesCubit(this._prefs)
      : super(PreferencesState(
          themeMode: ThemeMode.values.byName(_prefs.getString(_themeKey) ?? ThemeMode.light.name),
          currency: _prefs.getString(_currencyKey) ?? 'CDF',
          welcomeSeen: _prefs.getBool(_welcomeKey) ?? false,
        ));

  static const _themeKey = 'theme_mode';
  static const _currencyKey = 'currency';
  static const _welcomeKey = 'welcome_seen';
  final SharedPreferences _prefs;

  void setThemeMode(ThemeMode mode) {
    _prefs.setString(_themeKey, mode.name);
    emit(state.copyWith(themeMode: mode));
  }

  void setCurrency(String currency) {
    _prefs.setString(_currencyKey, currency);
    emit(state.copyWith(currency: currency));
  }

  void markWelcomeSeen() {
    _prefs.setBool(_welcomeKey, true);
    emit(state.copyWith(welcomeSeen: true));
  }
}
