# Builds the riga8 QA cart: make -C qa/romtest
ROM = build/riga8qa.nes

$(ROM): main.s nrom.cfg $(wildcard ../../engine/*.s) build/font.chr build/titles.inc
	ca65 -g -o build/main.o main.s
	ld65 -C nrom.cfg -o $@ build/main.o -m build/map.txt -Ln build/labels.txt

build/font.chr build/titles.inc: ../../tools/gen_assets.py
	python3 ../../tools/gen_assets.py build

clean:
	rm -rf build
