# Żychce · Sichts

Kronika wsi, gmina Konarzyny, powiat chojnicki. Wydanie pierwsze z 25 grudnia 2026 r.

## Czytanie

Otwórz `index.html`. Kronika zawiera reprodukcje dokumentów, mapę z punktami, spacer po wsi, indeks osób i niemieckie streszczenie. Wybierz przypis, żeby przejść do opisu źródła. Krótszą wersję, opowiedzianą po kolei, otwiera plik `opowiesc.html`.

Opowieść można też odsłuchać na stronie. Nagrania z katalogu `audio` czyta głos syntetyczny Google Chirp 3 HD (Algieba).

Obie strony, ilustracje i kroje pisma działają lokalnie. Odsyłacze do bibliotek, archiwów i sąsiednich kronik wymagają internetu.

Strona jest częścią serii [Ziemia Czarne](https://adamzorib.github.io/czarne/).

## Późniejsze poprawki

Edytuj teksty w `index.html` i `opowiesc.html`. Po zmianie faktów sprawdź oba. Kopie redakcyjne `Kronika.md` oraz `Zrodla.csv` powstają z głównej kroniki:

```sh
python3 narzedzia/eksport.py
python3 narzedzia/sprawdz.py
```

Skrypty korzystają ze standardowej biblioteki Pythona 3.

## Źródła i prawa do materiałów

- Okładka: Żychce (Sichts) na niemieckiej mapie 1:25 000, arkusz Sampohl z 1940 roku.
- Pochodzenie pozostałych materiałów podano w podpisach i wykazie źródeł. Przy dalszym wykorzystaniu zachowaj podpisy i sprawdź warunki właściwe dla danego materiału. Licencje krojów pisma znajdują się w katalogu `assets`.
