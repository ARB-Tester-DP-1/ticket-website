# FAQ

**Kann ich von unterwegs zugreifen?**
Ja, über das VPN der FRITZ!Box (WireGuard) oder über eine öffentliche Adresse, siehe [Zugang aus dem Internet](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG_INTERNET.md).

**Stört das Pi-hole?**
Nein. Verwendet wird nur Port 8443. Die Einstellungen von Pi-hole werden nicht angefasst.

**Warum warnt der Browser?**
Das Zertifikat stammt vom Pi selbst. Auf eigenen Geräten lässt sich das [Stammzertifikat installieren](https://github.com/ARB-Tester-DP-1/ticket-website/blob/main/docs/ANLEITUNG.md#zertifikat).

**Gehen Tickets bei einer Aktualisierung verloren?**
Nein. Die Daten liegen getrennt vom Programm und werden vorher gesichert.

**Wie schnell ist eine Änderung auf dem Pi?**
Nach dem Merge laufen die Prüfungen, danach fragt der Pi spätestens nach etwa 11 Minuten nach. Sofort: `sudo systemctl start ittickets-update`.

**Verschickt das System E-Mails?**
Nein. Neues steht nur in der Anwendung, ungelesene Tickets sind fett.
