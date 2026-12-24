import 'package:flutter/material.dart';
import 'package:intl/date_symbol_data_local.dart';
import 'package:intl/intl.dart';
import 'package:shared_preferences/shared_preferences.dart';

import 'app.dart';
import 'core/config.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  AppConfig.ensureReleaseConfiguration();
  Intl.defaultLocale = 'fr';
  await initializeDateFormatting('fr');
  final preferences = await SharedPreferences.getInstance();
  runApp(DsjpoApp(dependencies: AppDependencies.create(preferences)));
}
