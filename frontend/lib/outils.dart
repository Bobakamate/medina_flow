// Petites fonctions d'affichage.

/// 850 -> « 850 m », 1250 -> « 1,3 km ».
String texteDistance(int metres) {
  if (metres < 1000) return '${(metres / 10).round() * 10} m';
  return '${(metres / 1000).toStringAsFixed(1).replaceAll('.', ',')} km';
}

/// 18.8 -> « 18,8 % ».
String textePourcent(double v) => '${v.toStringAsFixed(1).replaceAll('.', ',')} %';

/// Heure d'arrivée dans [minutes] minutes, au format 17:10.
String heureArrivee(int minutes) {
  final h = DateTime.now().add(Duration(minutes: minutes));
  return '${h.hour.toString().padLeft(2, '0')}:${h.minute.toString().padLeft(2, '0')}';
}
