-- Dane testowe dla systemu zarządzania zadaniami zespołu marketingu (H1)
-- Hasło testowe dla wszystkich użytkowników: Haslo123!

BEGIN;

-- 1. Użytkownicy (1 admin + 2 aktywnych członków + 1 usunięty członek + 1 osoba spoza zespołu)
INSERT INTO users (name, email, password_hash, is_active) VALUES
    ('Administrator Systemu', 'admin@campaign.pl',   '$2b$12$DXLbClTAPICq5DcyiH/B0OmBkPkl.i4ljSjet.smNdbJv4K/AD.hK', TRUE),
    ('Hanna Kowalska',        'hanna@campaign.pl',   '$2b$12$DXLbClTAPICq5DcyiH/B0OmBkPkl.i4ljSjet.smNdbJv4K/AD.hK', TRUE),
    ('Andrzej Nowak',         'andrzej@campaign.pl', '$2b$12$DXLbClTAPICq5DcyiH/B0OmBkPkl.i4ljSjet.smNdbJv4K/AD.hK', TRUE),
    ('Marek Wiśniewski',      'marek@campaign.pl',   '$2b$12$DXLbClTAPICq5DcyiH/B0OmBkPkl.i4ljSjet.smNdbJv4K/AD.hK', TRUE),
    ('Kasia Zielińska',       'kasia@campaign.pl',   '$2b$12$DXLbClTAPICq5DcyiH/B0OmBkPkl.i4ljSjet.smNdbJv4K/AD.hK', TRUE);

-- Członkowie zespołu (Kasia id=5 celowo pominięta - osoba spoza zespołu; Marek id=4 usunięty z zespołu)
INSERT INTO team_members (user_id, role, is_active) VALUES
    (1, 'admin',  TRUE),
    (2, 'member', TRUE),
    (3, 'member', TRUE),
    (4, 'member', FALSE);

-- 2. Tablice (2 aktywne + 1 zarchiwizowana)
INSERT INTO boards (name, description, archived_at, is_active) VALUES
    ('Black Friday 2026',      'Główna kampania promocyjna na Czarny Piątek i Cyber Monday.', NULL,                   TRUE),
    ('Wyprzedaż letnia',       'Kampania czyszczenia magazynów i promocji sezonowych.',        NULL,                   TRUE),
    ('Kampania wiosenna 2026', 'Zakończona kampania wizerunkowa na start wiosny.',            now() - interval '30 days', TRUE);

-- 3. Zadania (20 zadań we wszystkich statusach, w tym zaległe, zarchiwizowane, z wykonawcami i bez)
INSERT INTO tasks (board_id, title, description, status, priority, due_date, archived_at, is_active) VALUES
    -- Tablica 1: Black Friday 2026 (zadania 1-10)
    (1, 'Projekt głównego banera na stronę startową', 'Przygotować wersję desktop (1920x600) oraz mobile.', 'done', 'high', CURRENT_DATE - 10, NULL, TRUE),
    (1, 'Konfiguracja kodów rabatowych w sklepie', 'Kod BF2026 na -30% dla całego asortymentu.', 'done', 'high', CURRENT_DATE - 7, NULL, TRUE),
    (1, 'Zarchiwizowane: Wstępny research konkurencji', 'Analiza zeszłorocznych ofert konkurencji.', 'done', 'low', CURRENT_DATE - 20, now() - interval '15 days', TRUE),
    (1, 'Zarchiwizowane: Wybór agencji influencer marketingu', 'Porównanie 3 ofert podwykonawców.', 'done', 'medium', CURRENT_DATE - 18, now() - interval '12 days', TRUE),
    (1, 'Przygotowanie kreacji na Instagram Stories', 'Seria 5 kafelków z odliczaniem do startu promocji.', 'review', 'high', CURRENT_DATE - 2, NULL, TRUE), -- zaległe
    (1, 'Napisanie treści newslettera zapowiadającego', 'Tekst maila wysyłanego 48h przed startem.', 'review', 'medium', CURRENT_DATE + 2, NULL, TRUE),
    (1, 'Montaż wideo promocyjnego 15s na Reels i TikTok', 'Dynamiczny montaż z lektorem i napisami.', 'in_progress', 'high', CURRENT_DATE - 1, NULL, TRUE), -- zaległe
    (1, 'Ustawienie kampanii remarketingowej Meta Ads', 'Grupy odbiorców porzucających koszyk z ostatnich 30 dni.', 'in_progress', 'high', CURRENT_DATE + 4, NULL, TRUE),
    (1, 'Przygotowanie regulaminu promocji Black Friday', 'Konsultacja zapisów z działem prawnym.', 'todo', 'medium', CURRENT_DATE - 3, NULL, TRUE), -- zaległe
    (1, 'Podsumowanie wyników i raport ROI po kampanii', 'Zebranie danych z GA4 i systemów reklamowych.', 'todo', 'low', CURRENT_DATE + 14, NULL, TRUE),

    -- Tablica 2: Wyprzedaż letnia (zadania 11-17)
    (2, 'Sesja zdjęciowa nowej kolekcji plażowej', 'Zdjęcia plenerowe oraz packshoty na białym tle.', 'done', 'high', CURRENT_DATE - 12, NULL, TRUE),
    (2, 'Zarchiwizowane: Zamówienie gadżetów plażowych', 'Leżaki i torby z logo dla topowych klientów.', 'done', 'low', CURRENT_DATE - 25, now() - interval '20 days', TRUE),
    (2, 'Szablon HTML mailingu wyprzedażowego', 'Responsywny szablon przetestowany w Litmusie.', 'review', 'medium', CURRENT_DATE + 1, NULL, TRUE),
    (2, 'Harmonogram postów na Instagram i Facebook', 'Plan publikacji na 3 tygodnie wyprzedaży.', 'in_progress', 'medium', CURRENT_DATE - 4, NULL, TRUE), -- zaległe
    (2, 'Aktualizacja cen promocyjnych w feedzie produktowym', 'Sprawdzenie poprawności cen w Google Merchant Center.', 'in_progress', 'high', CURRENT_DATE + 3, NULL, TRUE),
    (2, 'Współpraca barterowa z mikroinfluencerami', 'Wysyłka paczek PR do 10 twórców.', 'todo', 'medium', CURRENT_DATE + 6, NULL, TRUE),
    (2, 'Przygotowanie grafik do sekcji Bestsellery', 'Miniatury kategorii na stronę główną.', 'todo', 'low', NULL, NULL, TRUE),

    -- Tablica 3: Kampania wiosenna 2026 (zarchiwizowana tablica, zadania 18-20)
    (3, 'Koncepcja kreatywna kampanii wiosennej', 'Key visual i hasło przewodnie kampanii.', 'done', 'high', CURRENT_DATE - 45, now() - interval '31 days', TRUE),
    (3, 'Kampania mailingowa powitalna wiosna', 'Wysyłka do pełnej bazy subskrybentów.', 'done', 'medium', CURRENT_DATE - 40, now() - interval '31 days', TRUE),
    (3, 'Raport końcowy kampanii wiosennej', 'Prezentacja wyników dla zarządu.', 'done', 'medium', CURRENT_DATE - 32, now() - interval '30 days', TRUE);

-- 4. Przypisania wykonawców (część zadań ma wielu wykonawców, część jednego, a zadania 10, 16, 17 są bez wykonawcy)
INSERT INTO assignments (task_id, user_id) VALUES
    (1, 2), (1, 3), -- wielu wykonawców
    (2, 1),
    (3, 2),
    (4, 1), (4, 3),
    (5, 2), (5, 3), -- wielu wykonawców
    (6, 2),
    (7, 3),
    (8, 1), (8, 3), -- wielu wykonawców
    (9, 1),
    (11, 2),
    (12, 3),
    (13, 2), (13, 3),
    (14, 2),
    (15, 1),
    (18, 2),
    (19, 3),
    (20, 1);

-- 5. Etykiety (6 etykiet)
INSERT INTO labels (name, color) VALUES
    ('grafika',     '#3a299c'),
    ('mailing',     '#00b8e6'),
    ('Instagram',   '#f32fb2'),
    ('copywriting', '#FF9800'),
    ('wideo',       '#36f436'),
    ('pilne',       '#740707');

-- 6. Przypisania etykiet do zadań
INSERT INTO task_labels (task_id, label_id) VALUES
    (1, 1), (1, 6),
    (5, 1), (5, 3), (5, 6),
    (6, 2), (6, 4),
    (7, 3), (7, 5), (7, 6),
    (8, 6),
    (9, 4),
    (11, 1),
    (13, 1), (13, 2),
    (14, 3), (14, 4),
    (17, 1),
    (18, 1),
    (19, 2);

-- 7. Komentarze (w tym komentarze od Marka id=4, który jest usuniętym członkiem zespołu)
INSERT INTO comments (task_id, author_id, content) VALUES
    (1, 2, 'Wrzucam pierwszą wersję banera do akceptacji.'),
    (1, 1, 'Wygląda świetnie, zatwierdzam do publikacji na stronie.'),
    (5, 4, 'Pamiętajcie o zachowaniu bezpiecznych marginesów pod interfejs Instagram Stories!'),
    (5, 2, 'Poprawione zgodnie z uwagą Marka, gotowe do review.'),
    (7, 3, 'Czekam jeszcze na ścieżkę lektorską, dzisiaj wieczorem składam całość.'),
    (14, 4, 'Wstępny harmonogram postów z poprzedniego miesiąca wrzuciłem na dysk wspólny.'),
    (14, 2, 'Dzięki, bazuję na tym pliku przy układaniu nowych dat.');

COMMIT;
