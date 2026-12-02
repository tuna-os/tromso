// Prints how many font families Qt's font database has, then quits.
// scripts/check-image-qt-fonts.sh runs it in the image (tuna-os/tromso#600).
import QtQuick

Item {
    Component.onCompleted: {
        const families = Qt.fontFamilies();
        console.log("QT_FONT_FAMILIES " + families.length + " " + families.slice(0, 8).join(", "));
        Qt.quit();
    }
}
