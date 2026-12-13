import 'package:flutter/material.dart';

/// Couleurs de l'application : blanc, noir, orange, gris.
class Couleurs {
  static const orange = Color(0xFFF09700);
  static const orangeFonce = Color(0xFFB55A00);
  static const orangeClair = Color(0xFFF6CC86);
  static const orangePale = Color(0xFFFDF1DC);
  static const noir = Color(0xFF1A1A1A);
  static const gris = Color(0xFF6B6B6B);
  static const grisClair = Color(0xFFE3E3E3);
  static const bleuPosition = Color(0xFF2F6FED);
}

ThemeData themeApplication() {
  final base = ColorScheme.fromSeed(seedColor: Couleurs.orange, brightness: Brightness.light).copyWith(
    primary: Couleurs.orange,
    onPrimary: Couleurs.noir,
    secondary: Couleurs.noir,
    surface: Colors.white,
    onSurface: Couleurs.noir,
  );
  return ThemeData(
    useMaterial3: true,
    colorScheme: base,
    scaffoldBackgroundColor: Colors.white,
    appBarTheme: const AppBarTheme(
      backgroundColor: Colors.white,
      foregroundColor: Couleurs.noir,
      elevation: 0,
      scrolledUnderElevation: 0,
      titleTextStyle: TextStyle(color: Couleurs.noir, fontSize: 19, fontWeight: FontWeight.w700),
    ),
    cardTheme: const CardThemeData(color: Colors.white, surfaceTintColor: Colors.transparent),
    filledButtonTheme: FilledButtonThemeData(
      style: FilledButton.styleFrom(
        backgroundColor: Couleurs.orange,
        foregroundColor: Couleurs.noir,
        minimumSize: const Size.fromHeight(50),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
      ),
    ),
    outlinedButtonTheme: OutlinedButtonThemeData(
      style: OutlinedButton.styleFrom(
        foregroundColor: Couleurs.noir,
        minimumSize: const Size.fromHeight(50),
        side: const BorderSide(color: Couleurs.noir, width: 1.5),
        shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(12)),
        textStyle: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700),
      ),
    ),
    navigationBarTheme: NavigationBarThemeData(
      backgroundColor: Colors.white,
      indicatorColor: Couleurs.orange,
      labelTextStyle: WidgetStateProperty.all(const TextStyle(fontSize: 12, fontWeight: FontWeight.w600)),
    ),
    inputDecorationTheme: InputDecorationTheme(
      border: OutlineInputBorder(borderRadius: BorderRadius.circular(10)),
      focusedBorder: OutlineInputBorder(
        borderRadius: BorderRadius.circular(10),
        borderSide: const BorderSide(color: Couleurs.orange, width: 2),
      ),
    ),
  );
}
