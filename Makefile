.PHONY: test validate build-deb lintian install-user uninstall-user clean

APP_ID := io.github.tareqadnan.packageinstaller

test:
	python3 -m unittest discover -s tests -v

validate:
	mkdir -p build/validate
	cp data/$(APP_ID).desktop.in build/validate/$(APP_ID).desktop
	cp data/$(APP_ID).metainfo.xml.in build/validate/$(APP_ID).metainfo.xml
	desktop-file-validate build/validate/$(APP_ID).desktop
	appstreamcli validate --no-net --pedantic build/validate/$(APP_ID).metainfo.xml
	rm -rf build/validate

build-deb:
	python3 scripts/build_deb.py

lintian: build-deb
	lintian --pedantic -E -I dist/package-installer_1.0.0-1_all.deb

install-user:
	./install.sh

uninstall-user:
	./uninstall.sh

clean:
	rm -rf dist build __pycache__ */__pycache__
