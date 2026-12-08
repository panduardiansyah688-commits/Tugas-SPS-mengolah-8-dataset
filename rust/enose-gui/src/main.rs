mod backend;

use cxx_qt_lib::{QGuiApplication, QQmlApplicationEngine, QUrl};

fn main() {
    let mut app = QGuiApplication::new();
    let mut engine = QQmlApplicationEngine::new();
    if let Some(engine_pin) = engine.as_mut() {
        engine_pin.load(&QUrl::from("qrc:/qt/qml/com/its/enose/qml/Main.qml"));
    }
    if let Some(app_pin) = app.as_mut() {
        app_pin.exec();
    }
}
