"use strict";
// Local-only translations for server messages; no remote translation requests.
(function (root, factory) {
  const locales = typeof module === "object" && module.exports ? require("./locales.js") : root.BearLocales;
  const api = factory(locales);
  if (typeof module === "object" && module.exports) module.exports = api;
  else root.BearI18n = api;
})(typeof self !== "undefined" ? self : this, function (locales) {
  const supported = ["zh", "en", ...locales.codes];
  const names = { zh: "中文", en: "English", es: "Español", id: "Bahasa Indonesia", de: "Deutsch", ru: "Русский" };
  const rows = {
    "By tapping Generate plan you agree that your game name, game ID, troops, heroes and stats will be saved on the {p0} admin's computer, only for bear-hunt planning. What-if trials are not saved.": ["Al generar el plan, aceptas que tu nombre, ID, tropas, héroes y atributos se guarden en el ordenador del administrador de {p0}, solo para organizar la caza del oso. Las simulaciones no se guardan.", "Dengan membuat rencana, kamu menyetujui penyimpanan nama, ID game, pasukan, hero, dan atribut di komputer admin {p0}, hanya untuk pengaturan berburu beruang. Simulasi tidak disimpan.", "Mit dem Erstellen stimmst du zu, dass Spielname, Spiel-ID, Truppen, Helden und Werte auf dem Computer des {p0}-Admins ausschließlich für die Bärenjagdplanung gespeichert werden. Simulationen werden nicht gespeichert.", "Создавая план, вы соглашаетесь сохранить имя, ID, войска, героев и характеристики на компьютере администратора {p0} только для планирования охоты на медведя. Симуляции не сохраняются."],
    "Your own rally": ["Tu concentración", "Rally sendiri", "Deine Rallye", "Свой сбор"],
    "Strongest rally": ["Concentración más fuerte", "Rally terkuat", "Stärkste Rallye", "Сильнейший сбор"],
    "2nd strongest rally": ["Segunda concentración", "Rally terkuat kedua", "Zweitstärkste Rallye", "Второй по силе сбор"],
    "Regular rally (join early)": ["Concentración normal (entrar pronto)", "Rally biasa (bergabung awal)", "Normale Rallye (früh beitreten)", "Обычный сбор (войти раньше)"],
    "Regular rally (fill-in)": ["Concentración normal (cubrir huecos)", "Rally biasa (isi tempat kosong)", "Normale Rallye (auffüllen)", "Обычный сбор (заполнить места)"],
    "Bad request": ["Datos no válidos", "Data tidak valid", "Ungültige Anfrage", "Некорректные данные"],
    "Not found": ["No encontrado", "Tidak ditemukan", "Nicht gefunden", "Не найдено"],
    "Wrong token": ["Código de acceso incorrecto", "Token akses salah", "Falscher Zugangscode", "Неверный код доступа"],
    "Too many people are calculating right now; please try again shortly.": ["Hay demasiadas personas calculando. Inténtalo en un momento.", "Terlalu banyak orang sedang menghitung. Coba lagi sebentar.", "Gerade berechnen zu viele Personen einen Plan. Versuche es gleich erneut.", "Сейчас слишком много расчётов. Повторите попытку немного позже."],
    "Too many calculations; please wait a few minutes.": ["Demasiados cálculos. Espera unos minutos.", "Terlalu banyak perhitungan. Tunggu beberapa menit.", "Zu viele Berechnungen. Warte einige Minuten.", "Слишком частые расчёты. Подождите несколько минут."],
    "Too many adjustments; please wait a bit. Showing an estimate for now.": ["Demasiados ajustes. Espera un poco; por ahora se muestra una estimación.", "Terlalu banyak perubahan. Tunggu sebentar; sementara menampilkan perkiraan.", "Zu viele Anpassungen. Warte kurz; vorerst wird eine Schätzung angezeigt.", "Слишком частые изменения. Подождите; пока показана приблизительная оценка."],
    "Bad request; please reload the page and try again.": ["Datos no válidos. Recarga la página e inténtalo de nuevo.", "Format data tidak valid. Muat ulang halaman lalu coba lagi.", "Ungültige Anfrage. Lade die Seite neu und versuche es erneut.", "Неверный формат данных. Обновите страницу и повторите попытку."],
    "Request too large.": ["Los datos enviados son demasiado grandes.", "Data yang dikirim terlalu besar.", "Die gesendeten Daten sind zu groß.", "Отправленные данные слишком велики."],
    "Something went wrong; please send a screenshot to the admin.": ["Se ha producido un error. Envía una captura al administrador.", "Terjadi kesalahan. Kirim tangkapan layar ke admin.", "Ein Fehler ist aufgetreten. Sende dem Admin einen Screenshot.", "Произошла ошибка. Отправьте скриншот администратору."],
    "The calculation timed out; please try again.": ["Se agotó el tiempo de cálculo. Inténtalo de nuevo.", "Waktu perhitungan habis. Coba lagi.", "Zeitüberschreitung bei der Berechnung. Versuche es erneut.", "Время расчёта истекло. Попробуйте ещё раз."],
    "Please submit from the planner page.": ["Envía los datos desde la página del planificador.", "Kirim data dari halaman pengatur pasukan.", "Sende die Daten über die Planerseite.", "Отправляйте данные со страницы планировщика."],
    "Too much feedback at once; please wait a few minutes.": ["Demasiados comentarios seguidos. Espera unos minutos.", "Terlalu banyak masukan sekaligus. Tunggu beberapa menit.", "Zu viel Feedback auf einmal. Warte einige Minuten.", "Слишком много отзывов подряд. Подождите несколько минут."],
    "Please write at least 2 characters.": ["Escribe al menos 2 caracteres.", "Tulis setidaknya 2 karakter.", "Schreibe mindestens 2 Zeichen.", "Введите не менее 2 символов."],
    "Feedback can be at most 1000 characters.": ["El comentario puede tener hasta 1000 caracteres.", "Masukan maksimal 1000 karakter.", "Feedback darf höchstens 1000 Zeichen enthalten.", "Отзыв может содержать не более 1000 символов."],
    "The feedback box is full; please contact the admin directly.": ["El buzón está lleno. Contacta directamente con el administrador.", "Kotak masukan penuh. Hubungi admin langsung.", "Das Feedbackpostfach ist voll. Kontaktiere den Admin direkt.", "Раздел отзывов заполнен. Свяжитесь с администратором напрямую."],
    "The save code must be 4–12 letters or digits.": ["El código de guardado debe tener entre 4 y 12 letras o dígitos.", "Kode penyimpanan harus 4–12 huruf atau angka.", "Der Speichercode muss aus 4–12 Buchstaben oder Ziffern bestehen.", "Код сохранения должен содержать от 4 до 12 латинских букв или цифр."],
    "This name / ID has a save code and none was entered, so this result was not saved (the plan is still shown). Ask the admin to reset a forgotten code.": ["Este nombre o ID tiene un código que no has indicado. El resultado no se ha guardado, pero puedes ver el plan. Si has olvidado el código, pide al administrador que lo restablezca.", "Nama atau ID ini memiliki kode, tetapi belum diisi. Hasil tidak disimpan, namun rencana tetap ditampilkan. Minta admin mereset kode jika lupa.", "Für diesen Namen oder diese ID ist ein Code festgelegt, der nicht eingegeben wurde. Das Ergebnis wurde nicht gespeichert; der Plan bleibt sichtbar. Bei Verlust kann der Admin den Code zurücksetzen.", "Для этого имени или ID установлен код, но он не введён. Результат не сохранён, однако план показан. Если забыли код, попросите администратора сбросить его."],
    "Wrong save code, so this result was not saved (the plan is still shown). Ask the admin to reset a forgotten code.": ["Código incorrecto. El resultado no se ha guardado, pero el plan sigue visible. Si lo has olvidado, pide al administrador que lo restablezca.", "Kode salah. Hasil tidak disimpan, tetapi rencana tetap ditampilkan. Minta admin mereset kode jika lupa.", "Falscher Speichercode. Das Ergebnis wurde nicht gespeichert, der Plan bleibt sichtbar. Bei Verlust hilft der Admin.", "Неверный код сохранения. Результат не сохранён, но план показан. Если забыли код, попросите администратора сбросить его."],
    "Too many wrong save codes; try again in 10 minutes. This result was not saved (the plan is still shown).": ["Demasiados códigos incorrectos. Espera 10 minutos. El resultado no se ha guardado, pero el plan sigue visible.", "Terlalu banyak kode salah. Coba lagi dalam 10 menit. Hasil tidak disimpan, tetapi rencana tetap ditampilkan.", "Zu viele falsche Codes. Versuche es in 10 Minuten erneut. Das Ergebnis wurde nicht gespeichert; der Plan bleibt sichtbar.", "Слишком много неверных кодов. Повторите через 10 минут. Результат не сохранён, но план показан."],
    "This result couldn't be saved (the plan is still shown); please try again later.": ["No se pudo guardar el resultado; el plan sigue visible. Inténtalo más tarde.", "Hasil tidak dapat disimpan; rencana tetap ditampilkan. Coba lagi nanti.", "Das Ergebnis konnte nicht gespeichert werden; der Plan bleibt sichtbar. Versuche es später erneut.", "Не удалось сохранить результат; план остаётся доступен. Попробуйте позже."],
    "Please enter your game name (1–32 characters)": ["Indica tu nombre en el juego (1–32 caracteres)", "Masukkan nama dalam game (1–32 karakter)", "Gib deinen Spielnamen ein (1–32 Zeichen)", "Укажите имя в игре (1–32 символа)"],
    "Game ID must be digits only": ["El ID del juego solo puede contener dígitos", "ID game hanya boleh berisi angka", "Die Spiel-ID darf nur Ziffern enthalten", "ID игрока должен содержать только цифры"],
    "Troop counts can't all be 0": ["Las cantidades de tropas no pueden ser todas 0", "Jumlah semua pasukan tidak boleh 0", "Nicht alle Truppenanzahlen dürfen 0 sein", "Численность всех типов войск не может быть нулевой"],
    "{p0} must be a whole number": ["{p0}: introduce un número entero", "{p0}: masukkan bilangan bulat", "{p0}: eine ganze Zahl eingeben", "{p0}: введите целое число"],
    "{p0} must be a number": ["{p0}: introduce un número", "{p0}: masukkan angka", "{p0}: eine Zahl eingeben", "{p0}: введите число"],
    "{p0} must be between {p1} and {p2}": ["{p0}: debe estar entre {p1} y {p2}", "{p0}: harus antara {p1} dan {p2}", "{p0}: muss zwischen {p1} und {p2} liegen", "{p0}: значение должно быть от {p1} до {p2}"],
    "{p0} hero {p1} quality is invalid": ["{p0}: calidad del {p1} del héroe no válida", "{p0}: kualitas {p1} hero tidak valid", "{p0}: ungültige Qualität für {p1} des Helden", "{p0}: неверное качество предмета {p1} героя"],
    "{p0} hero gear: enter the helmet and boots separately": ["{p0}: indica el casco y las botas por separado", "{p0}: isi helm dan sepatu secara terpisah", "{p0}: Helm und Stiefel getrennt eingeben", "{p0}: укажите шлем и сапоги отдельно"],
    "{p0} gems: enter {p1} levels": ["{p0}: indica los niveles de {p1} gemas", "{p0}: isi level {p1} permata", "{p0}: die Stufen von {p1} Edelsteinen eingeben", "{p0}: укажите уровни {p1} самоцветов"],
    "Please choose {p0}'s first skill level": ["Elige el nivel de la primera habilidad de {p0}", "Pilih level skill pertama {p0}", "Wähle die erste Fähigkeitsstufe von {p0}", "Выберите уровень первого навыка героя {p0}"],
    "Your rally's {p0} hero must be one you own": ["El héroe de {p0} de tu concentración debe ser uno que tengas", "Hero {p0} rally sendiri harus kamu miliki", "Der Held für {p0} deiner Rallye muss dir gehören", "Герой типа {p0} в своём сборе должен быть у вас в наличии"],
    "{p0} can only carry {p1}, below the alliance's recommended {p2}; it is filled to capacity.": ["{p0} solo puede llevar {p1}, menos que los {p2} recomendados. Se llena hasta su capacidad.", "{p0} hanya dapat membawa {p1}, di bawah rekomendasi {p2}. Barisan diisi hingga kapasitasnya.", "{p0} kann nur {p1} tragen, weniger als die empfohlenen {p2}. Der Marsch wird bis zur Kapazität gefüllt.", "{p0} вмещает только {p1}, меньше рекомендуемых {p2}. Отряд заполняется до предела."],
    "Not enough troops for every march to reach the recommended size, so that minimum is ignored; consider sending fewer marches.": ["No hay tropas suficientes para que todas las marchas alcancen el tamaño recomendado. Se omite ese mínimo; considera enviar menos marchas.", "Pasukan tidak cukup agar tiap barisan mencapai rekomendasi. Batas minimum diabaikan; pertimbangkan mengurangi jumlah barisan.", "Die Truppen reichen nicht für die empfohlene Größe aller Märsche. Das Minimum entfällt; erwäge weniger Märsche.", "Войск не хватает на рекомендуемую численность каждого отряда. Этот минимум не применяется; попробуйте отправить меньше отрядов."],
    "Troops and capacity don't fit: {p0}": ["Las tropas y la capacidad no son compatibles: {p0}", "Pasukan dan kapasitas tidak sesuai: {p0}", "Truppen und Kapazität passen nicht zusammen: {p0}", "Численность и вместимость несовместимы: {p0}"],
    "Start your own rally every wave; use pet and title buffs on this one.": ["Inicia tu concentración en cada oleada; aplica aquí los bonos de mascota y título.", "Buka rally sendiri tiap gelombang; gunakan bonus pet dan gelar di barisan ini.", "Starte in jeder Welle eine eigene Rallye und nutze hier Haustier- und Titelboni.", "В каждой волне начинайте свой сбор; бонусы питомца и должности используйте для него."],
    "Only join the strongest rally{p0}. Don't join anything else unless you're sure to be back before its next rally.": ["Entra solo en la concentración más fuerte{p0}. Entra en otra únicamente si regresarás antes de su siguiente salida.", "Hanya bergabung dengan rally terkuat{p0}. Masuk rally lain hanya jika yakin pulang sebelum rally terkuat berikutnya.", "Tritt nur der stärksten Rallye{p0} bei. Nutze andere nur, wenn du vor ihrer nächsten Rallye sicher zurück bist.", "Вступайте только в сильнейший сбор{p0}. В другие — лишь если точно вернётесь до следующего сильнейшего сбора."],
    "Join the 2nd strongest rally{p0}; if your strongest-rally march is away, send this one there instead.": ["Entra en la segunda concentración{p0}; si la marcha de la más fuerte está fuera, usa esta para sustituirla.", "Masuk rally terkuat kedua{p0}; jika barisan rally terkuat belum pulang, gunakan barisan ini sebagai pengganti.", "Tritt der zweitstärksten Rallye{p0} bei. Ist dein Marsch für die stärkste unterwegs, schicke stattdessen diesen dorthin.", "Вступайте во второй по силе сбор{p0}; если основной отряд сильнейшего сбора занят, замените его этим."],
    "Join the 2nd strongest rally{p0}.": ["Entra en la segunda concentración{p0}.", "Masuk rally terkuat kedua{p0}.", "Tritt der zweitstärksten Rallye{p0} bei.", "Вступайте во второй по силе сбор{p0}."],
    "Regular rallies: join as early as possible, so your skill is more likely to count and you don't get cut off.": ["Entra pronto en las concentraciones normales para que tu habilidad tenga más posibilidades de contar y no quedarte fuera.", "Bergabunglah seawal mungkin ke rally biasa agar skill lebih mungkin terpilih dan pasukan tidak terpotong.", "Tritt normalen Rallyes früh bei, damit deine Fähigkeit eher zählt und deine Truppen nicht gekürzt werden.", "В обычные сборы вступайте раньше: так навык скорее будет учтён, а войска не отсекут из-за заполнения."],
    "Join any rally that still has room.": ["Entra en cualquier concentración con plazas libres.", "Masuk rally mana pun yang masih memiliki tempat.", "Tritt einer beliebigen Rallye mit freien Plätzen bei.", "Вступайте в любой сбор, где ещё есть место."],
    "Join: {p0}{p1}.": ["Entra en: {p0}{p1}.", "Bergabung: {p0}{p1}.", "Beitreten: {p0}{p1}.", "Вступить: {p0}{p1}."],
    "At the start of each wave, start your own rally with {p0}.": ["Al inicio de cada oleada, abre tu concentración con {p0}.", "Di awal tiap gelombang, buka rally sendiri dengan {p0}.", "Starte zu Beginn jeder Welle deine eigene Rallye mit {p0}.", "В начале каждой волны откройте свой сбор отрядом {p0}."],
    "Keep {p0} for the strongest rally and join as soon as it opens.{p1}": ["Reserva {p0} para la concentración más fuerte y entra en cuanto abra.{p1}", "Siapkan {p0} untuk rally terkuat dan masuk segera saat dibuka.{p1}", "Reserviere {p0} für die stärkste Rallye und tritt sofort bei.{p1}", "Оставьте {p0} для сильнейшего сбора и вступайте сразу после открытия.{p1}"],
    " If it's away, send {p0} instead.": [" Si está fuera, envía {p0} en su lugar.", " Jika belum pulang, kirim {p0} sebagai pengganti.", " Ist er unterwegs, sende stattdessen {p0}.", " Если он занят, отправьте вместо него {p0}."],
    "{p0}: join the 2nd strongest rally.": ["{p0}: entra en la segunda concentración.", "{p0}: masuk rally terkuat kedua.", "{p0}: der zweitstärksten Rallye beitreten.", "{p0}: вступить во второй по силе сбор."],
    "{p0}: join regular rallies, as early as possible.": ["{p0}: entra en concentraciones normales lo antes posible.", "{p0}: masuk rally biasa seawal mungkin.", "{p0}: normalen Rallyes möglichst früh beitreten.", "{p0}: вступать в обычные сборы как можно раньше."],
    "{p0}: send last, into any rally with room.": ["{p0}: envía al final, a cualquier concentración con plazas.", "{p0}: kirim terakhir ke rally yang masih memiliki tempat.", "{p0}: zuletzt in eine Rallye mit freien Plätzen schicken.", "{p0}: отправить последними в любой сбор со свободными местами."],
    "If you can't keep up, skip {p0} first: missing the strongest rally costs far more than one fewer march.": ["Si no puedes atender todo, omite primero {p0}: perder la concentración más fuerte cuesta mucho más que enviar una marcha menos.", "Jika kewalahan, kurangi {p0} terlebih dahulu: kehilangan rally terkuat jauh lebih merugikan daripada satu barisan lebih sedikit.", "Wenn es zu viel wird, lasse zuerst {p0} aus: Die stärkste Rallye zu verpassen kostet viel mehr als ein Marsch weniger.", "Если не успеваете, сначала откажитесь от {p0}: пропуск сильнейшего сбора обойдётся дороже одного неотправленного отряда."],
    "You're not starting your own rally: gear, gems, master attack and pets only count in a rally you start (official rule: a rally uses the starter's stats), so only Hunting Instinct was applied.": ["No inicias tu concentración: el equipo, las gemas, el ataque de maestro y las mascotas solo cuentan en concentraciones propias. Solo se ha aplicado Instinto de caza.", "Kamu tidak membuka rally sendiri: perlengkapan, permata, serangan master, dan pet hanya berlaku pada rally sendiri. Hanya Naluri Berburu yang diterapkan.", "Du startest keine eigene Rallye. Ausrüstung, Edelsteine, Meisterangriff und Haustiere zählen nur dort, daher wurde nur Jagdinstinkt angewandt.", "Вы не открываете свой сбор: снаряжение, самоцветы, атака мастера и питомцы действуют только в нём. Учтён только охотничий инстинкт."],
    "Your rally has no {p0} hero, so the {p1} hero gear / exclusive you entered wasn't used.": ["Tu concentración no tiene héroe de {p0}, por lo que el equipo de héroe o exclusivo de {p1} no se ha usado.", "Rally sendiri tidak memiliki hero {p0}, jadi perlengkapan hero atau eksklusif {p1} yang diisi tidak dipakai.", "Deine Rallye hat keinen Helden für {p0}; die eingegebene Helden- oder Exklusivausrüstung für {p1} wurde nicht genutzt.", "В своём сборе нет героя типа {p0}, поэтому указанное снаряжение героя или особое снаряжение для {p1} не учтено."],
    "{p0}'s exclusive gear values haven't been verified yet, so the admin's values are used.": ["Los valores del equipo exclusivo de {p0} no están verificados; se usan los del administrador.", "Nilai perlengkapan eksklusif {p0} belum diverifikasi; nilai admin digunakan.", "Die Exklusivwerte von {p0} sind ungeprüft; die Adminwerte werden verwendet.", "Значения особого снаряжения героя {p0} не проверены; используются значения администратора."],
    "{p0} troops can't be sent (not enough capacity): inf {p1}, cav {p2}, arc {p3}.": ["No pueden enviarse {p0} tropas por falta de capacidad: inf. {p1}, cab. {p2}, arq. {p3}.", "{p0} pasukan tidak dapat dikirim karena kapasitas kurang: inf. {p1}, kav. {p2}, pan. {p3}.", "{p0} Truppen können wegen fehlender Kapazität nicht entsandt werden: Inf. {p1}, Kav. {p2}, Bogen {p3}.", "Из-за нехватки вместимости нельзя отправить {p0} воинов: пех. {p1}, кав. {p2}, луч. {p3}."],
    "{p0}: no suitable lead hero (first skill must be offensive, and not a blue hero), so no heroes.": ["{p0}: sin líder adecuado (primera habilidad ofensiva y héroe no azul), por lo que va sin héroes.", "{p0}: tidak ada pemimpin sesuai (skill pertama ofensif dan bukan hero biru), jadi tanpa hero.", "{p0}: kein geeigneter Anführer (erste Fähigkeit offensiv, kein blauer Held), daher ohne Helden.", "{p0}: нет подходящего ведущего (нужен атакующий первый навык, герой не синий), поэтому без героев."],
    "First skills not verified yet, so these heroes are only used for capacity for now: {p0}.": ["Estas primeras habilidades aún no están verificadas; por ahora los héroes solo aumentan la capacidad: {p0}.", "Skill pertama belum diverifikasi, jadi hero ini sementara hanya menambah kapasitas: {p0}.", "Erste Fähigkeiten ungeprüft; diese Helden dienen vorerst nur der Kapazität: {p0}.", "Первые навыки пока не проверены; эти герои используются только для вместимости: {p0}."],
    "Save each march as a troop preset (x0–x6), choosing to save by troop count, not by ratio. Saving by ratio fills to capacity and can exceed the alliance cap.": ["Guarda cada marcha como formación (x0–x6) por cantidad de tropas. Guardar por proporción llena la capacidad y puede superar el límite de la alianza.", "Simpan tiap barisan sebagai preset (x0–x6) berdasarkan jumlah pasukan. Menyimpan rasio akan mengisi kapasitas penuh dan bisa melebihi batas aliansi.", "Speichere jeden Marsch als Truppenvorlage (x0–x6) nach Truppenanzahl. Nach Verhältnis gespeicherte Vorlagen füllen die Kapazität und können das Allianzlimit überschreiten.", "Сохраните каждый отряд как шаблон (x0–x6) по количеству воинов. Сохранение по пропорции заполнит вместимость и может превысить лимит альянса."],
    "Place heroes in the listed order: in a joining march the first one is the lead, and only its first skill counts in someone else's rally.": ["Coloca los héroes en el orden indicado. Al unirte a otra concentración, el primero lidera y solo cuenta su primera habilidad.", "Pasang hero sesuai urutan. Pada barisan yang bergabung, hero pertama menjadi pemimpin dan hanya skill pertamanya yang berlaku.", "Setze die Helden in der angegebenen Reihenfolge ein. Beim Beitritt führt der erste Held; nur seine erste Fähigkeit zählt in fremden Rallyes.", "Ставьте героев в указанном порядке: при вступлении ведущим является первый, и в чужом сборе учитывается только его первый навык."],
    "Joining marches: at most {p0}, ideally {p1}+; your own rally has no cap. Type in the numbers from the table instead of maxing out.": ["Al unirte: máximo {p0}, idealmente {p1} o más. Tu concentración no tiene ese límite. Introduce las cantidades de la tabla.", "Barisan bergabung: maksimal {p0}, idealnya {p1} ke atas. Rally sendiri tidak memiliki batas ini. Isi angka sesuai tabel.", "Beitretende Märsche: höchstens {p0}, idealerweise mindestens {p1}. Für deine eigene Rallye gilt dieses Limit nicht. Übernimm die Tabellenwerte.", "Для вступающих отрядов: не более {p0}, желательно от {p1}. Для своего сбора этого лимита нет. Вводите числа из таблицы."],
    "After entering the numbers, the troop ratio at the bottom of the march screen should match the 'in game' percentages (they're shares of march capacity).": ["Tras introducir las cantidades, los porcentajes inferiores deben coincidir con «En el juego»: son proporciones de la capacidad de marcha.", "Setelah mengisi angka, rasio di bawah layar barisan harus sesuai persentase «Dalam game», yaitu bagian dari kapasitas barisan.", "Nach der Eingabe sollten die Anteile unten im Marschfenster den Prozentwerten „Im Spiel“ entsprechen; sie beziehen sich auf die Marschkapazität.", "После ввода чисел доли внизу экрана отправки должны совпадать с процентами «В игре»: они рассчитаны от вместимости отряда."],
    "When your troop counts change, recalculate and save the presets again.": ["Si cambia tu número de tropas, vuelve a calcular y guardar las formaciones.", "Jika jumlah pasukan berubah, hitung ulang dan simpan preset lagi.", "Wenn sich deine Truppenanzahl ändert, berechne neu und speichere die Vorlagen erneut.", "При изменении численности войск пересчитайте план и сохраните шаблоны заново."],
    "Troop numbers come from the V7.3 robust model, which picks the split that holds up best across several damage assumptions. Your own rally is adjusted by the stats you entered (a rally uses the starter's stats, so they only affect your own rally; blanks use the admin's values). Your rally heroes' own skills aren't modeled yet (only exclusive-gear rally skills are), so changing those heroes or their skill levels doesn't change the estimate. Rally strengths and stat conversions are estimates and get recalibrated after each event.": ["Las tropas se reparten con el modelo robusto V7.3, que busca una distribución estable entre varias hipótesis de daño. Tu concentración se ajusta con tus atributos; los campos vacíos usan los del administrador. Las habilidades propias de los héroes aún no se modelan, salvo las de concentración del equipo exclusivo: cambiar héroes o niveles de habilidad no cambia esa estimación. La fuerza de las concentraciones y la conversión de atributos son estimaciones que se recalibran tras los eventos.", "Pembagian pasukan memakai model robust V7.3 untuk hasil stabil dalam beberapa asumsi damage. Rally sendiri disesuaikan dengan atribut yang diisi; kolom kosong memakai nilai admin. Skill hero sendiri belum dimodelkan, kecuali skill rally dari perlengkapan eksklusif: mengganti hero atau level skill tidak mengubah estimasi tersebut. Kekuatan rally dan konversi atribut berupa estimasi yang dikalibrasi setelah event.", "Die Truppenverteilung stammt aus dem robusten V7.3-Modell, das mehrere Schadensannahmen berücksichtigt. Deine eigene Rallye wird mit deinen Werten angepasst; leere Felder nutzen Adminwerte. Eigene Heldenfähigkeiten sind noch nicht modelliert, außer Rallyefähigkeiten der Exklusivausrüstung. Ein Wechsel der Helden oder Fähigkeitsstufen ändert diese Schätzung daher nicht. Rallyestärken und Werteumrechnungen sind Schätzungen, die nach Events angepasst werden.", "Распределение рассчитано устойчивой моделью V7.3 с несколькими предположениями об уроне. Свой сбор корректируется по введённым характеристикам; пустые поля используют значения администратора. Собственные навыки героев пока не моделируются, кроме навыков сбора от особого снаряжения: замена героев или уровней навыков не меняет эту оценку. Сила сборов и пересчёт характеристик приблизительны и уточняются после событий."],
    "By tapping Calculate you agree that your game name, troops and heroes will be saved for {p0} bear-hunt planning.": ["Al generar el plan, aceptas guardar tu nombre, tropas y héroes para organizar la caza del oso de {p0}.", "Dengan membuat rencana, kamu menyetujui penyimpanan nama, pasukan, dan hero untuk pengaturan berburu beruang {p0}.", "Mit dem Erstellen stimmst du zu, dass Spielname, Truppen und Helden für die Bärenjagdplanung von {p0} gespeichert werden.", "Создавая план, вы соглашаетесь сохранить имя, войска и героев для планирования охоты на медведя в {p0}."],
  };
  const messages = Object.fromEntries(locales.codes.map((lang, i) => [lang, Object.fromEntries(Object.entries(rows).map(([key, values]) => [key, values[i]]))]));
  const fieldTerms = {
    "count": ["cantidad", "jumlah", "Anzahl", "количество"],
    "enhancement": ["mejora", "penguatan", "Verstärkung", "усиление"],
    "mastery": ["maestría", "penguasaan", "Meisterschaft", "мастерство"],
    "capacity bonus": ["capacidad adicional", "tambahan kapasitas", "Zusatzkapazität", "прибавка вместимости"],
    "exclusive gear level": ["nivel de equipo exclusivo", "level perlengkapan eksklusif", "Exklusivausrüstungsstufe", "уровень особого снаряжения"],
    "lord gear attack": ["ataque del equipo del señor", "serangan perlengkapan lord", "Herrscherausrüstungsangriff", "атака снаряжения правителя"],
    "gem level": ["nivel de gema", "level permata", "Edelsteinstufe", "уровень самоцвета"],
  };
  function normalize(value) {
    const code = String(value || "").toLowerCase().replace(/_/g, "-").split("-")[0];
    return code === "in" ? "id" : supported.includes(code) ? code : null;
  }
  function detect(values) {
    for (const value of values || []) { const code = normalize(value); if (code) return code; }
    return "en";
  }
  function heroName(hero, lang) {
    // The locale code "id" is Indonesian, not a hero's internal id property.
    return lang === "zh" ? hero.zh : hero.en || hero.zh;
  }
  function fieldLabel(value, lang) {
    const ui = locales.ui[lang], i = locales.codes.indexOf(lang);
    const types = { Infantry: ui.inf, infantry: ui.inf, Cavalry: ui.cav, cavalry: ui.cav, Archers: ui.arc, archers: ui.arc };
    if (types[value]) return types[value];
    const direct = { "March capacity without heroes": ui.base, "Number of marches": ui.marches, "Set attack bonus": ui.st_set, "Master troop attack": ui.st_master, "Hunting Instinct level": ui.st_hunt, "Pet gaze skill level": ui.st_gaze, helmet: ui.helmet, boots: ui.boots };
    if (direct[value]) return direct[value];
    for (const type of ["Infantry", "Cavalry", "Archers"]) {
      if (!value.startsWith(type + " ")) continue;
      const rest = value.slice(type.length + 1);
      const gear = /^hero (helmet|boots) (enhancement|mastery)$/.exec(rest);
      if (gear) return `${types[type]} · ${direct[gear[1]]} · ${fieldTerms[gear[2]][i]}`;
      const term = rest.replace(/^hero /, "");
      if (fieldTerms[term]) return `${types[type]} · ${fieldTerms[term][i]}`;
    }
    const skill = /^(.*) first skill level$/.exec(value);
    if (skill) return `${skill[1]} · ${ui.s1_pick}`;
    const cap = /^(.*) capacity bonus$/.exec(value);
    if (cap) return `${cap[1]} · ${fieldTerms["capacity bonus"][i]}`;
    return value;
  }
  const patterns = Object.keys(rows).filter(key => /\{p\d+\}/.test(key)).map(key => {
    const keys = [];
    const parts = key.split(/(\{p\d+\})/).map(part => {
      if (/^\{p\d+\}$/.test(part)) { keys.push(part.slice(1, -1)); return "([\\s\\S]*?)"; }
      return part.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    });
    return { key, keys, regex: new RegExp("^" + parts.join("") + "$") };
  });
  function format(key, args, lang) {
    const template = messages[lang][key];
    const labelArgs = /must be| hero | gems:/.test(key);
    return template.replace(/\{(p\d+)\}/g, (_, id) => {
      const value = String(args[id] ?? "");
      if (labelArgs && (id === "p0" || key === "{p0} hero {p1} quality is invalid")) return fieldLabel(value, lang);
      if (key.startsWith("Your rally has no ")) return fieldLabel(value, lang);
      if (key.startsWith("Keep ") && id === "p1") return text(value, lang);
      if (key === "Join: {p0}{p1}." && id === "p0") return text(value, lang);
      return value;
    });
  }
  function text(value, lang) {
    if (!messages[lang]) return value;
    if (messages[lang][value]) return messages[lang][value];
    for (const pattern of patterns) {
      const match = pattern.regex.exec(value);
      if (match) return format(pattern.key, Object.fromEntries(pattern.keys.map((key, i) => [key, match[i + 1]])), lang);
    }
    // Preserve custom admin text verbatim if no translation is available.
    return value;
  }
  function message(value, lang) {
    if (!value) return "";
    if (typeof value === "string") return text(value, lang);
    if (value[lang]) return value[lang];
    const meta = value._i18n;
    if (meta && messages[lang]?.[meta.key]) return format(meta.key, meta.args, lang);
    return text(value.en || value.zh || "", lang);
  }
  return { supported, names, normalize, detect, heroName, ui: locales.ui, messages, message, text };
});
