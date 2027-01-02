"""The front layer every request passes through before it reaches the tool.

- rules.py   which addresses exist, and what kind each one is
- limits.py  how often a visitor may call
- record.py  who called what, and how it went
- layer.py   puts them in front of the app, numbers each request and refuses oversized ones

It knows nothing about players or scouting, so it can move to a service of its own later.
"""
