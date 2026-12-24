import 'package:equatable/equatable.dart';

import 'catalog.dart';

class User extends Equatable {
  const User({
    required this.id,
    required this.email,
    this.firstName = '',
    this.lastName = '',
    this.phone = '',
  });

  factory User.fromJson(Json json) => User(
        id: json['id'] as int,
        email: json['email'] as String,
        firstName: json['first_name'] as String? ?? '',
        lastName: json['last_name'] as String? ?? '',
        phone: json['phone'] as String? ?? '',
      );

  final int id;
  final String email;
  final String firstName;
  final String lastName;
  final String phone;

  String get fullName => '$firstName $lastName'.trim();

  @override
  List<Object?> get props => [id, email, firstName, lastName, phone];
}
