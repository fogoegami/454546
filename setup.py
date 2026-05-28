#!/usr/bin/python
# -*- coding: utf-8 -*-
from distutils.core import setup

pkg = 'Extensions.xtraEvent'
setup(name='enigma2-plugin-extensions-xtraevents',
       version='5.2',
       description='Plugin to show extra events for enigma2 skins.',
       packages=[pkg],
       package_dir={pkg: 'usr'},
       package_data={pkg: ['keymap.xml', 'languages', 'plugin.png', '*/*.png', '*/*.jpg', '*/*.xml', '*/*.ttf', '*/*/*.png']},
      )
