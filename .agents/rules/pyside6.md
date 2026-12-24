# PySide6 is mandatory

All AAAA desktop user interfaces must use PySide6, including dialogs, previews, settings and new tools. Use Qt Widgets, native signals and slots, and shared styling. Keep Qt imports out of processing modules. Long-running operations must leave the event loop responsive. Update widgets only on the GUI thread.

Keep technical selection keys independent of translated labels. Provide German and English UI text. Test window construction and relevant interactions in a Qt environment.

Do not introduce or extend tkinter, other GUI toolkits or the legacy adapter for new UI features. Existing legacy code is retained solely for migration and recovery. Default launchers must always select PySide6 and must never silently fall back.
