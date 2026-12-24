import 'package:equatable/equatable.dart';
import 'package:intl/intl.dart';

/// Montant renvoyé par l'API. L'application ne fait jamais de calcul
/// sur les montants : elle affiche ceux calculés par le serveur.
class Money extends Equatable {
  const Money(this.amount, this.currency);

  factory Money.fromJson(Map<String, dynamic> json) =>
      Money(num.parse(json['amount'].toString()), json['currency'] as String);

  static Money? maybe(Object? json) =>
      json == null ? null : Money.fromJson(json as Map<String, dynamic>);

  final num amount;
  final String currency;

  static final _cdf = NumberFormat('#,##0', 'fr');
  static final _decimal = NumberFormat('#,##0.00', 'fr');

  /// « 56 000 CDF », « 20,00 USD ».
  String format() {
    final number = currency == 'CDF' ? _cdf.format(amount) : _decimal.format(amount);
    return '$number $currency';
  }

  @override
  String toString() => format();

  @override
  List<Object?> get props => [amount, currency];
}

/// Lit un nombre envoyé en texte ou en nombre (« 2800.0000 » ou 2800).
num? parseNum(Object? value) => switch (value) {
      null => null,
      num n => n,
      _ => num.tryParse(value.toString()),
    };

DateTime? parseDate(Object? value) =>
    value == null ? null : DateTime.parse(value as String).toLocal();
