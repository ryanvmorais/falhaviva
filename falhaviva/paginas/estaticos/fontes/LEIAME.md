# Fontes

As duas fontes das páginas, reduzidas ao que elas usam e servidas pelo próprio site. A licença é a [OFL 1.1](OFL.txt), sem nome reservado, e vai ao ar ao lado dos arquivos.

| Fonte            | Autoria                              | Uso                              | Eixos                                      |
| ---------------- | ------------------------------------ | -------------------------------- | ------------------------------------------ |
| Archivo          | The Archivo Project Authors          | Texto                            | Peso de 400 a 800 e largura de 100 a 118   |
| Spline Sans Mono | The Spline Sans Mono Project Authors | CVE, pacote, versão e comando    | Peso de 400 a 600                          |

## Origem

Baixadas em 2026-12-01 da distribuição latina do Google Fonts; as licenças, do repositório dele.

| Original                  | Endereço                                                                           | Licença                                                                 |
| ------------------------- | ---------------------------------------------------------------------------------- | ----------------------------------------------------------------------- |
| `archivo-latin.woff2`     | `https://fonts.gstatic.com/s/archivo/v25/k3kQo8UDI-1M0wlSfdnoLg.woff2`             | `https://github.com/google/fonts/blob/main/ofl/archivo/OFL.txt`         |
| `spline-latin.woff2`      | `https://fonts.gstatic.com/s/splinesansmono/v13/R70BjzAei_CDNLfgZxrW6wrZOF2WX5KZmA.woff2` | `https://github.com/google/fonts/blob/main/ofl/splinesansmono/OFL.txt` |

## Hash (SHA-256)

| Arquivo                  | Hash                                                               |
| ------------------------ | ------------------------------------------------------------------ |
| `archivo-latin.woff2`    | `e3a28eade21a900c7155a247757f4b2834c07bb7ef07ad7efa55cebaac1e8f5e` |
| `spline-latin.woff2`     | `46b7dcafe3e51dbe87be1bafaac3fed7646db1fe0a146647a6ffce3699f2752d` |
| `archivo.woff2`          | `6caa268ee4cafb23d73dbdbc350fd6935eee61b6d92310456e0c7e6851a5b283` |
| `spline-sans-mono.woff2` | `3e355132a84a52a1c8ec2a69c45830566d6d8a959a6d252cc5da0703409cc6ad` |

Os dois primeiros são os originais, que não ficam no repositório. O `tests/test_estaticos.py` confere os outros dois.

## Redução

Tira os eixos e os caracteres que as páginas não usam. Os textos são em português e em inglês, com as setas e as aspas tipográficas.

```bash
UNI="U+0020-007E,U+00A0-00FF,U+0131,U+0152-0153,U+2010-2015,U+2018-201A,U+201C-201E,U+2022,U+2026,U+202F,U+2032-2033,U+2039-203A,U+20AC,U+2122,U+2190-2193,U+2212,U+FEFF,U+FFFD"
FERRAMENTA="uvx --exclude-newer 7days --from fonttools[woff]==4.68.0"

$FERRAMENTA fonttools varLib.instancer --no-recalc-timestamp archivo-latin.woff2 wght=400:800 wdth=100:118 -o a.ttf
$FERRAMENTA pyftsubset a.ttf --unicodes="$UNI" --layout-features='ccmp,locl,tnum,liga,kern,mark,mkmk' --flavor=woff2 --output-file=archivo.woff2
$FERRAMENTA fonttools varLib.instancer --no-recalc-timestamp spline-latin.woff2 wght=400:600 -o s.ttf
$FERRAMENTA pyftsubset s.ttf --unicodes="$UNI" --layout-features='ccmp,locl,kern' --flavor=woff2 --output-file=spline-sans-mono.woff2
```

Ao refazer uma redução, mude o hash aqui e no teste.
