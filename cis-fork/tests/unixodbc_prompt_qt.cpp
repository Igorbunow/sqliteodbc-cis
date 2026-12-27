// Test-only unixODBC UI plug-in. Qt's offscreen platform keeps this dialog
// out of the user's session. All selection data comes from the test fixture.
#include <QApplication>
#include <QComboBox>
#include <QDialog>
#include <QDialogButtonBox>
#include <QPushButton>
#include <QTest>
#include <QTimer>
#include <QVBoxLayout>
#include <cstring>
#include <odbcinst.h>

static unsigned calls[2];

extern "C" unsigned cis_dialog_count(int wide)
{
    return calls[wide != 0];
}

static bool selectDsn(QString &value, bool wide)
{
    int argc = 1;
    char name[] = "cis-prompt";
    char *argv[] = {name, nullptr};
    if (qgetenv("QT_QPA_PLATFORM") != "offscreen")
        return false;
    QApplication app(argc, argv);
    QDialog dialog;
    QVBoxLayout layout(&dialog);
    QComboBox choices;
    choices.addItem("Unused");
    choices.addItem(QString::fromUtf8(qgetenv("CIS_TEST_DSN")));
    layout.addWidget(&choices);
    QDialogButtonBox buttons(QDialogButtonBox::Ok | QDialogButtonBox::Cancel);
    layout.addWidget(&buttons);
    QObject::connect(&buttons, &QDialogButtonBox::accepted, &dialog, &QDialog::accept);
    QObject::connect(&buttons, &QDialogButtonBox::rejected, &dialog, &QDialog::reject);
    QTimer::singleShot(0, &dialog, [&] {
        if (dialog.isVisible())
            ++calls[wide];
        QTest::keyClick(&choices, Qt::Key_Down);
        auto action = qEnvironmentVariableIsSet("CIS_TEST_CANCEL")
            ? QDialogButtonBox::Cancel : QDialogButtonBox::Ok;
        QTest::mouseClick(buttons.button(action), Qt::LeftButton);
    });
    if (dialog.exec() != QDialog::Accepted)
        return false;
    value = choices.currentText();
    return true;
}

extern "C" BOOL ODBCDriverConnectPrompt(HWND, SQLCHAR *out, SQLSMALLINT capacity)
{
    QString value;
    if (!selectDsn(value, false))
        return false;
    const QByteArray encoded = value.toUtf8();
    if (encoded.size() >= capacity)
        return false;
    std::memcpy(out, encoded.constData(), encoded.size() + 1);
    return true;
}

extern "C" BOOL ODBCDriverConnectPromptW(HWND, SQLWCHAR *out, SQLSMALLINT capacity)
{
    static_assert(sizeof(SQLWCHAR) == 2, "Expected UTF-16 SQLWCHAR");
    QString value;
    if (!selectDsn(value, true) || value.size() >= capacity)
        return false;
    std::memcpy(out, value.utf16(), 2 * (value.size() + 1));
    return true;
}

extern "C" HWND cis_dialog_owner(int missing)
{
    static ODBCINSTWND available = {"cisPromptTest", nullptr};
    static ODBCINSTWND absent = {"cisMissingTest", nullptr};
    return missing ? &absent : &available;
}
