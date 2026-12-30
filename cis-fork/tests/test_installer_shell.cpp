// Offline policy checks. Does not write to the registry or filesystem.
#include "../packaging/installer-shell.cpp"
#include <cassert>
#include <cstdio>

static DWORD registerResult, listResult;
static int sessions;
static DWORD WINAPI beginQuery(DWORD *session, DWORD flags, WCHAR *key)
{
    assert(!flags && key && !sessions);
    *session=17;
    ++sessions;
    return ERROR_SUCCESS;
}
static DWORD WINAPI addFile(DWORD session, UINT count, LPCWSTR *paths, UINT apps,
                            RM_UNIQUE_PROCESS *, UINT services, LPCWSTR *)
{
    assert(session==17 && count==1 && same(paths[0],L"example.dll") && !apps && !services);
    return registerResult;
}
static DWORD WINAPI getUsers(DWORD session, UINT *, UINT *count, RM_PROCESS_INFO *apps, DWORD *)
{
    assert(session==17 && *count>=2);
    *count=2;
    apps[0].Process.dwProcessId=42;
    wcscpy(apps[0].strAppName,L"SQLite\nCLI");
    apps[1].Process.dwProcessId=80;
    return listResult;
}
static DWORD WINAPI finishQuery(DWORD session)
{
    assert(session==17 && sessions==1);
    --sessions;
    return ERROR_SUCCESS;
}

static void lockMessages()
{
    auto query=[] { return usingFile(L"example.dll",beginQuery,addFile,getUsers,finishQuery); };
    Str msg=busyMessage(L"example.dll",ERROR_SHARING_VIOLATION,false,query());
    assert(!sessions && msg.find(L"SQLite CLI (PID 42)")!=Str::npos &&
           msg.find(L"PID 80")!=Str::npos && msg.find(L"Retry")!=Str::npos);
    listResult=ERROR_MORE_DATA;
    assert(query().empty() && !sessions);
    registerResult=ERROR_ACCESS_DENIED;
    listResult=ERROR_SUCCESS;
    assert(query().empty() && !sessions);
    assert(usingFile(L"example.dll",nullptr,addFile,getUsers,finishQuery).empty() && !sessions);
    msg=busyMessage(L"x64",ERROR_SHARING_VIOLATION,true,L"");
    assert(msg.find(L".exit")!=Str::npos && msg.find(L"resmon.exe")!=Str::npos);
    msg=busyMessage(L"x64",ERROR_ACCESS_DENIED,true,L"");
    assert(msg.find(L"Access denied")!=Str::npos && msg.find(L"PID")==Str::npos);
    puts("PASS file owners, directory search, access denied and session cleanup");
}

int main()
{
    lockMessages();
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
        // The CLI checkbox selects both sqlite3.exe and cis-snapshot.exe.
        int perArch=1 + ((mask & 1) ? 2 : 0) + !!(mask & 2) + !!(mask & 4);
        assert(count == 5 + ((mask & 6) ? 2 : 0) + (!!(mask & 8) + !!(mask & 16)) * perArch);
    }
    puts("PASS PATH ownership, fallback, long values, Start menu and 24 component masks");
}
