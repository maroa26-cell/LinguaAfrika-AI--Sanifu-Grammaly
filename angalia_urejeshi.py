"""angalia_urejeshi.py - Hukataa makosa MAPYA ya majaribio, bila kudai majaribio ya zamani yote yapite.

Repo ina majaribio mengi ya zamani yanayoshindwa (mengi yanatafuta faili kwenye /tmp). Badala ya CI kuwa nyekundu
daima, faili tests/msingi_wa_makosa.txt linahifadhi orodha ya yanayojulikana kushindwa. Hati hii inaendesha pytest na:
  - inashindwa (exit 1) kama jaribio LISILOKUWA kwenye orodha limeshindwa au limetoa ERROR;
  - inaripoti majaribio yaliyorekebishwa (yaliyo kwenye orodha lakini sasa yanapita) ili uyaondoe kwenye orodha.

Matumizi (kutoka mzizi wa repo):
    python angalia_urejeshi.py                  # ukaguzi
    python angalia_urejeshi.py --andika-msingi  # andika upya orodha (baada ya kurekebisha majaribio)
"""
import os
import re
import subprocess
import sys

KIINI = os.path.dirname(os.path.abspath(__file__))
MSINGI = os.path.join(KIINI, "tests", "msingi_wa_makosa.txt")
KICHWA = ("# Majaribio yanayojulikana kushindwa (CI haikatai haya). Ondoa mstari ukirekebisha jaribio.\n"
          "# Zalisha upya: python angalia_urejeshi.py --andika-msingi\n")


def endesha_pytest():
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-rfE", "-p", "no:cacheprovider"],
                       cwd=KIINI, capture_output=True, text=True)
    nje = p.stdout + p.stderr
    makosa = set()
    for mstari in nje.splitlines():
        m = re.match(r"^(?:FAILED|ERROR) (\S.*?)(?: - .*)?$", mstari)
        if m:
            makosa.add(m.group(1).strip())
    muhtasari = [x for x in nje.splitlines() if re.search(r"\d+ (passed|failed|error)", x)]
    return makosa, (muhtasari[-1] if muhtasari else "(hakuna muhtasari)"), p.returncode, nje


def soma_msingi():
    if not os.path.exists(MSINGI):
        return set()
    with open(MSINGI, encoding="utf-8") as f:
        return {x.strip() for x in f if x.strip() and not x.startswith("#")}


def main(argv):
    makosa, muhtasari, rc, nje = endesha_pytest()
    print(f"pytest: {muhtasari}")
    if rc not in (0, 1) and not makosa:
        print(nje[-1500:])
        print("pytest haikukamilika vizuri (si kushindwa kwa majaribio); angalia pato hapo juu.")
        return 2
    if "--andika-msingi" in argv:
        with open(MSINGI, "w", encoding="utf-8", newline="\n") as f:
            f.write(KICHWA + "\n".join(sorted(makosa)) + "\n")
        print(f"Msingi umeandikwa: {len(makosa)} majaribio yanayojulikana kushindwa -> {os.path.relpath(MSINGI, KIINI)}")
        return 0
    msingi = soma_msingi()
    mapya = sorted(makosa - msingi)
    yaliyorekebishwa = sorted(msingi - makosa)
    if yaliyorekebishwa:
        print(f"\nYaliyorekebishwa ({len(yaliyorekebishwa)}), yanaweza kuondolewa kwenye msingi:")
        for x in yaliyorekebishwa[:15]:
            print("  +", x)
    if mapya:
        print(f"\nMAKOSA MAPYA ({len(mapya)}), hayako kwenye msingi:")
        for x in mapya:
            print("  -", x)
        return 1
    print(f"\nHakuna makosa mapya. (yanayojulikana: {len(msingi & makosa)})")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
