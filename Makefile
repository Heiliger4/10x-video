PY := .venv/bin/python
P  := cd pipeline &&

.PHONY: kaggle-pack film setup validate translate narration keyframes music shots assemble film-wan smoke clean
film: setup validate translate narration keyframes music shots assemble   ## whole pipeline, cached

film-wan: setup narration music   ## second cut: same voice and score, Wan 2.2 clips from outputs/clips -> outputs/final_wan/
	$(P) VARIANT=wan ../$(PY) shots.py
	$(P) VARIANT=wan ../$(PY) assemble.py

setup:
	@test -x $(PY) || (uv venv -q .venv && uv pip install -q --python $(PY) -r requirements.txt)
	@test -f .env || (echo "copy .env.example to .env and add your keys" && exit 1)
validate: ; $(P) ../$(PY) storyboard.py
translate: ; $(P) ../$(PY) translate.py
score-ace: ; $(P) ../$(PY) ace_space.py 120
kaggle-pack: ; $(P) ../$(PY) kaggle_pack.py
narration: ; $(P) ../$(PY) narration.py
keyframes: ; $(P) ../$(PY) keyframes.py
music: ; $(P) ../$(PY) music.py
shots: ; $(P) ../$(PY) shots.py
assemble: ; $(P) ../$(PY) assemble.py
smoke: ; $(P) ../$(PY) smoke_test.py
clean: ; rm -rf outputs/shots outputs/final


.PHONY: site deploy
site:   ## build the website into website/public/
	$(PY) website/build.py
deploy: site   ## build, then publish website/public/ to Vercel (needs `npx vercel login` once)
	npx --yes vercel website/public --prod
