// Offline policy checks. Does not write to the registry or filesystem.
#include "../packaging/installer-shell.cpp"
#include <cassert>
#include <cstdio>

int main()
{
    Str owned;
    const Str a = LR"(C:\CIS Tools\x64)", b = LR"(C:\CIS Tools\x86)";
    const Str saved = LR"(%SystemRoot%\system32;;C:\bin;)";
    Str text = editPath(saved, owned, a);
    assert(owned == a && text == saved+L";"+a);
    assert(editPath(text, owned, a) == text);
    text += L";C:\\new";
    text = editPath(text, owned, b);
    assert(owned == b && text == saved+L";C:\\new;"+b);
    assert(editPath(text, owned, L"") == saved+L";C:\\new" && owned.empty());
    Str original = L"\"c:\\CIS Tools\\x64\\\";C:\\bin";
    assert(editPath(original, owned, a) == original && owned.empty());
    assert(editPath(original, owned, L"") == original);
    text = editPath(L"", owned, b);
    assert(editPath(text, owned, L"")==L"" && owned.empty());
    text = editPath(Str(4000,L'A'),owned,b);
    assert(editPath(text,owned,L"")==Str(4000,L'A'));
    validateMenu(L"Development\\SQLite CIS");
    for (auto name : {L"",L"..",L"..\\Apps",L"Dev\\..\\Apps",L"D:\\Tools",L"\\Apps",
                      L"Apps\\",L"Startup",L"Dev\\startup",L"Dev\\\\Apps"}) {
        bool refused = false;
        try { validateMenu(name); } catch (const Str &) { refused = true; }
        assert(refused);
    }
    for (int mask = 8; mask <= 31; ++mask) {
        int count = 0;
        for (auto &f:inventory) count += required(f.name,mask);
        assert(count == 5 + ((mask & 6) ? 2 : 0) +
            (!!(mask & 8) + !!(mask & 16)) * (1 + !!(mask & 1) + !!(mask & 2) + !!(mask & 4)));
    }
    puts("PASS PATH ownership, fallback, long values, Start menu and 24 component masks");
}
