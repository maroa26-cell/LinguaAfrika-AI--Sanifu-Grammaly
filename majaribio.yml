name: Majaribio

on:
  push:
    branches: [main]
  pull_request:
  workflow_dispatch:
    inputs:
      tathmini_ya_moja_kwa_moja:
        description: "Endesha tathmini ya tafsiri halisi ya AI (inahitaji secret GEMINI_API_KEY na inagharimu)"
        type: boolean
        default: false
      idadi_ya_visa:
        description: "Idadi ya visa vya tathmini (0 = vyote 200)"
        default: "40"

concurrency:
  group: majaribio-${{ github.ref }}
  cancel-in-progress: true

jobs:
  seti-ya-dhahabu:
    name: Seti ya dhahabu na kinga (lazima ipite)
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - name: Sakinisha vifaa vya majaribio
        run: pip install pytest pandas requests
      - name: Endesha seti ya dhahabu
        run: python -m pytest tests/test_seti_ya_dhahabu.py -q

  hakuna-makosa-mapya:
    name: Hakuna makosa mapya kwenye majaribio yote (lazima ipite)
    runs-on: ubuntu-latest
    timeout-minutes: 10
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - name: Sakinisha vifaa vya majaribio
        run: pip install pytest pandas requests
      - name: Linganisha na msingi wa makosa yanayojulikana
        run: python angalia_urejeshi.py

  tathmini:
    name: Tathmini ya tafsiri halisi ya AI (kwa mkono tu)
    if: github.event_name == 'workflow_dispatch' && inputs.tathmini_ya_moja_kwa_moja
    runs-on: ubuntu-latest
    timeout-minutes: 60
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.11"
          cache: pip
      - name: Sakinisha vifaa vya app
        run: pip install -r requirements.txt
      - name: Endesha tathmini
        env:
          GEMINI_API_KEY: ${{ secrets.GEMINI_API_KEY }}
          GROQ_API_KEY: ${{ secrets.GROQ_API_KEY }}
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: python tathmini_seti_ya_dhahabu.py --kikomo "${{ inputs.idadi_ya_visa }}"
      - name: Pakia ripoti
        if: always()
        uses: actions/upload-artifact@v4
        with:
          name: ripoti-ya-tathmini
          path: ripoti_tathmini.json
