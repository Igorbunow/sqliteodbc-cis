// Unicode x86 NSIS plug-in for both Windows registry views. Runs inside the
// elevated wizard. Never execute an installed program to repair a partial install.
#define UNICODE
#define _UNICODE
#define WIN32_LEAN_AND_MEAN
#include <windows.h>
#include <restartmanager.h>
#include <wincrypt.h>
#include <shlobj.h>
#include <shellapi.h>
#include <sddl.h>
#include <string>
#include <vector>
#include <algorithm>
#include <cstring>


using Str = std::wstring;
static const wchar_t product[] = LR"(SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\SQLiteODBC-CIS)";
static const wchar_t state[] = LR"(SOFTWARE\SQLiteODBC-CIS\Setup)";
static const wchar_t driver[] = L"SQLite3 ODBC Driver (CIS fork)";
static const wchar_t odbc[] = LR"(SOFTWARE\ODBC\ODBCINST.INI\)";
struct File { const wchar_t *name, *stable, *rc1, *release10; };
static const File inventory[] = {
#include "installer-known.h"
    { LR"(x86\cis-snapshot.exe)", L"", L"", L"" },
    { LR"(x64\cis-snapshot.exe)", L"", L"", L"" },
    { LR"(arm64\cis-snapshot.exe)", L"", L"", L"" },
    // No pre-inventory ARM64 package exists. Require the recorded file digests.
    { LR"(arm64\sqlite3odbc-cis.dll)", L"", L"", L"" },
    { LR"(arm64\sqlite3.exe)", L"", L"", L"" },
    { LR"(arm64\cis-dbc.exe)", L"", L"", L"" },
    { LR"(arm64\cis-dbc-gui.exe)", L"", L"", L"" },
};

static void check(bool ok, const Str &message)
{
    if (!ok) throw message;
}
static bool same(const Str &a, const Str &b) { return !_wcsicmp(a.c_str(), b.c_str()); }
// The installer plug-in is x86. IsWow64Process alone can miss ARM64 hosts.
static USHORT hostMachine()
{
    FARPROC proc = GetProcAddress(GetModuleHandleW(L"kernel32.dll"), "IsWow64Process2");
    if (proc) {
        BOOL (WINAPI *query)(HANDLE, USHORT *, USHORT *);
        std::memcpy(&query, &proc, sizeof(query));
        USHORT process = 0, host = 0;
        if (query(GetCurrentProcess(), &process, &host) && host) return host;
    }
    // Vista/7 do not export IsWow64Process2. Use a native system query
    // instead of guessing the OS from this x86 process or its environment.
    SYSTEM_INFO info{};
    GetNativeSystemInfo(&info);
    switch (info.wProcessorArchitecture) {
    case PROCESSOR_ARCHITECTURE_AMD64: return IMAGE_FILE_MACHINE_AMD64;
    case PROCESSOR_ARCHITECTURE_ARM64: return IMAGE_FILE_MACHINE_ARM64;
    case PROCESSOR_ARCHITECTURE_INTEL: return IMAGE_FILE_MACHINE_I386;
    default: throw Str(L"Unsupported native Windows architecture.");
    }
}
static bool is64() { return hostMachine()!=IMAGE_FILE_MACHINE_I386; }
static REGSAM native() { return is64() ? KEY_WOW64_64KEY : KEY_WOW64_32KEY; }

struct Value {
    DWORD type = REG_NONE;
    Str text;
};
struct Key {
    HKEY key = nullptr;
    Key(HKEY hive, const Str &path, REGSAM view, bool write = false)
    {
        LONG rc = write ? RegCreateKeyExW(hive, path.c_str(), 0, nullptr, 0,
                    KEY_QUERY_VALUE | KEY_SET_VALUE | view, nullptr, &key, nullptr) :
                    RegOpenKeyExW(hive, path.c_str(), 0, KEY_READ | view, &key);
        check(rc == ERROR_SUCCESS || (!write && rc == ERROR_FILE_NOT_FOUND),
              L"Cannot open registry key " + path);
    }
    ~Key() { if (key) RegCloseKey(key); }
    Key(const Key &) = delete;
    Key &operator=(const Key &) = delete;

    Value read(const Str &name) const
    {
        DWORD size = 0, type = 0;
        if (!key) return {};
        LONG rc = RegQueryValueExW(key, name.c_str(), nullptr, &type, nullptr, &size);
        if (rc == ERROR_FILE_NOT_FOUND) return {};
        check(rc == ERROR_SUCCESS && (type == REG_SZ || type == REG_EXPAND_SZ) &&
              !(size % 2) && size <= 65536, L"Unexpected registry value " + name);
        std::vector<wchar_t> buf(size / 2 + 1);
        check(!RegQueryValueExW(key, name.c_str(), nullptr, &type, (BYTE*)buf.data(), &size)
              && size == (wcslen(buf.data()) + 1) * 2, L"Cannot read " + name);
        return {type, buf.data()};
    }
    Str get(const Str &name) const { return read(name).text; }
    void set(const Str &name, const Str &text, DWORD type = REG_SZ) const
    {
        LONG rc = type == REG_NONE ? RegDeleteValueW(key, name.c_str()) :
            RegSetValueExW(key, name.c_str(), 0, type, (const BYTE*)text.c_str(), (text.size()+1)*2);
        check(!rc || (type == REG_NONE && rc == ERROR_FILE_NOT_FOUND), L"Cannot update " + name);
    }
};

static DWORD attr(const Str &file)
{
    DWORD a = GetFileAttributesW(file.c_str());
    if (a == INVALID_FILE_ATTRIBUTES) {
        DWORD error = GetLastError();
        check(error == ERROR_FILE_NOT_FOUND || error == ERROR_PATH_NOT_FOUND,
              L"Cannot inspect " + file);
    } else check(!(a & FILE_ATTRIBUTE_REPARSE_POINT), L"Redirected path: " + file);
    return a;
}
static void safeFolder(const Str &path)
{
    check(path.size() > 3 && path.size() <= 185 && path[1] == ':' && path[2] == '\\' &&
          path.find_first_of(L"/:*?\"<>|;%$", 2) == Str::npos &&
          GetDriveTypeW(path.substr(0,3).c_str()) == DRIVE_FIXED,
          L"Choose a dedicated folder on a fixed local drive (max 185 characters).");
    wchar_t windows[MAX_PATH];
    check(GetSystemWindowsDirectoryW(windows, MAX_PATH) != 0, L"Cannot locate Windows.");
    for (size_t start = 3, end; start < path.size(); start = end + 1) {
        end = path.find(L'\\',start);
        Str part = path.substr(0,end);
        check(end != start && part.back() != '.' && part.back() != ' ' && !same(part, windows),
              L"Invalid or reserved directory " + part);
        DWORD a = attr(part);
        check(a == INVALID_FILE_ATTRIBUTES || (a & FILE_ATTRIBUTE_DIRECTORY), L"Not a folder: " + part);
        if (end == Str::npos) break;
    }
    check(path.back() != '\\', L"Choose a subfolder.");
}

// The elevated plug-in must not search the setup directory for optional DLLs.
// Only query Restart Manager. Never request shutdown or restart.
template<class T> static T rmFunction(HMODULE library, const char *name)
{
    FARPROC proc=GetProcAddress(library,name);
    T fn;
    static_assert(sizeof(fn)==sizeof(proc));
    std::memcpy(&fn,&proc,sizeof(fn));
    return fn;
}

static Str usingFile(const Str &path, decltype(&RmStartSession) start,
                     decltype(&RmRegisterResources) add, decltype(&RmGetList) list,
                     decltype(&RmEndSession) end)
{
    DWORD session=0, reasons=0;
    WCHAR key[CCH_RM_SESSION_KEY+1]={};
    if (!start || !add || !list || !end || start(&session,0,key)!=ERROR_SUCCESS) return {};
    LPCWSTR file=path.c_str();
    RM_PROCESS_INFO apps[8]={};
    UINT needed=0, count=8;
    DWORD rc=add(session,1,&file,0,nullptr,0,nullptr);
    if (rc==ERROR_SUCCESS) rc=list(session,&needed,&count,apps,&reasons);
    end(session);
    if (rc!=ERROR_SUCCESS || count>8) return {};
    Str owners;
    for (UINT i=0; i<count; ++i) {
        auto &app=apps[i];
        if (!app.Process.dwProcessId) continue;
        app.strAppName[CCH_RM_MAX_APP_NAME]=0;
        Str name=app.strAppName;
        for (auto &ch:name) if (ch<32) ch=L' ';
        owners+=L"\n  "+name.substr(0,64)+L" (PID "+std::to_wstring(app.Process.dwProcessId)+L")";
    }
    return owners;
}

static Str fileOwners(const Str &path)
{
    HMODULE lib=LoadLibraryExW(L"rstrtmgr.dll",nullptr,LOAD_LIBRARY_SEARCH_SYSTEM32);
    if (!lib) return {};
    struct Release {
        HMODULE lib;
        ~Release() { FreeLibrary(lib); }
    } release{lib};
    return usingFile(path,rmFunction<decltype(&RmStartSession)>(lib,"RmStartSession"),
                     rmFunction<decltype(&RmRegisterResources)>(lib,"RmRegisterResources"),
                     rmFunction<decltype(&RmGetList)>(lib,"RmGetList"),
                     rmFunction<decltype(&RmEndSession)>(lib,"RmEndSession"));
}

static Str busyMessage(const Str &path, DWORD error, bool folder, const Str &owners)
{
    Str msg=path+L"\nWindows error "+std::to_wstring(error)+L".\n\n";
    if (error==ERROR_ACCESS_DENIED)
        return msg+L"Access denied. Check your permissions and the file attributes before retrying.";
    if (folder)
        msg+=L"Windows cannot remove this folder while it is open. Save your work. "
             L"Type .exit in sqlite3, then close any terminal or Explorer window open in this folder.";
    else
        msg+=L"Save your work and close the applications using this file.";
    if (!owners.empty())
        msg+=L"\n\nApplications reported by Windows:"+owners;
    else
        msg+=L"\n\nTo find the process, run resmon.exe. Under CPU > Associated Handles, "
             L"search for the path above and check Image and PID.";
    return msg+L"\n\nClick Retry in this window.";
}

// A retry stays in the same wizard with its setup mutex held. Silent
// invocations fail immediately. Never stop processes or schedule a reboot.
struct Retry {
    HWND owner;
    bool interactive;

    void busy(const Str &path, DWORD error, bool folder=false) const
    {
        if (!interactive || (error!=ERROR_SHARING_VIOLATION && error!=ERROR_LOCK_VIOLATION &&
            error!=ERROR_ACCESS_DENIED && error!=ERROR_BUSY && error!=ERROR_CURRENT_DIRECTORY &&
            error!=ERROR_USER_MAPPED_FILE))
            throw Str(L"Cannot access ")+path+L" (Windows error "+std::to_wstring(error)+L").";
        // Restart Manager accepts file paths only. A directory needs a handle search.
        bool denied=error==ERROR_ACCESS_DENIED;
        Str msg=busyMessage(path,error,folder,folder || denied ? Str() : fileOwners(path));
        if (MessageBoxW(owner,msg.c_str(),denied ? L"SQLite ODBC CIS - access denied" :
                        folder ? L"SQLite ODBC CIS - folder in use" : L"SQLite ODBC CIS - file in use",
                        MB_ICONWARNING|MB_RETRYCANCEL)!=IDRETRY)
            throw Str(L"Operation cancelled for ")+path;
    }
};

static Str hashFile(const Str &name, Retry retry={nullptr,false})
{
    HANDLE file;
    for (;;) {
        check(!(attr(name) & FILE_ATTRIBUTE_DIRECTORY), L"Unexpected file type: " + name);
        file = CreateFileW(name.c_str(), GENERIC_READ, FILE_SHARE_READ, nullptr, OPEN_EXISTING,
                           FILE_FLAG_OPEN_REPARSE_POINT, nullptr);
        if (file!=INVALID_HANDLE_VALUE) break;
        retry.busy(name,GetLastError());
    }
    BYTE buf[16384], hash[32];
    HCRYPTPROV provider = 0;
    HCRYPTHASH h = 0;
    DWORD count = 0, size = sizeof(hash);
    bool ok = CryptAcquireContextW(&provider,nullptr,nullptr,PROV_RSA_AES,CRYPT_VERIFYCONTEXT) &&
              CryptCreateHash(provider,CALG_SHA_256,0,0,&h);
    while (ok) {
        ok = ReadFile(file, buf, sizeof(buf), &count, nullptr);
        if (!ok || !count) break;
        ok = CryptHashData(h,buf,count,0);
    }
    ok = ok && CryptGetHashParam(h,HP_HASHVAL,hash,&size,0) && size == sizeof(hash);
    if (h) CryptDestroyHash(h);
    if (provider) CryptReleaseContext(provider,0);
    CloseHandle(file);
    check(ok, L"Cannot verify " + name);
    Str result;
    for (BYTE b:hash) {
        result += L"0123456789abcdef"[b>>4];
        result += L"0123456789abcdef"[b&15];
    }
    return result;
}

// Preserve empty fields, original casing, unexpanded references and registry type.
// Keep the exact item we appended, never claim a user's existing entry.
static Str normalized(Str s)
{
    size_t a = s.find_first_not_of(L" \t\"");
    if (a == Str::npos) return {};
    return s.substr(a, s.find_last_not_of(L" \t\"\\") + 1 - a);
}
static Str editPath(Str text, Str &owned, const Str &requested)
{
    if (!owned.empty() && !same(requested,owned)) {
        for (size_t pos=0,end;;pos=end+1) {
            end = text.find(';',pos);
            if (text.substr(pos,end-pos) == owned) {
                if (pos) text.erase(pos-1,owned.size()+1);
                else text.erase(0,owned.size()+1);
                break;
            }
            if (end == Str::npos) break;
        }
        owned.clear();
    }
    if (requested.empty()) return text;
    for (size_t pos=0, end; ;pos=end+1) {
        end = text.find(';',pos);
        if (same(normalized(text.substr(pos,end-pos)), requested)) return text;
        if (end==Str::npos) break;
    }
    Str result = text + (text.empty() ? L"" : L";") + requested;
    check(result.size()<32767,L"PATH is too long. Clear the PATH option and retry.");
    owned = requested;
    return result;
}

static Str userSid()
{
    HANDLE token;
    check(OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &token), L"Cannot determine the current user.");
    DWORD n=0;
    GetTokenInformation(token,TokenUser,nullptr,0,&n);
    std::vector<BYTE> user(n);
    bool ok = GetTokenInformation(token,TokenUser,user.data(),n,&n);
    CloseHandle(token);
    LPWSTR text=nullptr;
    check(ok && ConvertSidToStringSidW(((TOKEN_USER*)user.data())->User.Sid,&text),L"Cannot read user SID.");
    Str sid(text);
    LocalFree(text);
    return sid;
}

static void updatePath(const Key &config, bool machine, const Str &target)
{
    Str name = machine ? L"MachinePath" : L"UserPath";
    Str owned = config.get(name);
    if (target.empty() && owned.empty()) return;
    Str sid;
    if (!machine) {
        sid = config.get(L"PathOwner");
        if (sid.empty()) sid=userSid();
        else check(sid == userSid(), L"Use the account that installed the user PATH entry.");
    }
    Key env(machine ? HKEY_LOCAL_MACHINE : HKEY_CURRENT_USER,
        machine ? LR"(SYSTEM\CurrentControlSet\Control\Session Manager\Environment)" :
                  L"Environment", native(), true);
    Value old = env.read(L"Path");
    Str next = editPath(old.text,owned,target);
    if (old.text != next) {
        if (config.get(name).empty()) config.set(name+L"Absent", old.type ? L"0" : L"1");
        bool drop = next.empty() && config.get(name+L"Absent")==L"1";
        env.set(L"Path",next,drop ? REG_NONE : old.type ? old.type : REG_EXPAND_SZ);
        SendMessageTimeoutW(HWND_BROADCAST,WM_SETTINGCHANGE,0,(LPARAM)L"Environment",
                            SMTO_ABORTIFHUNG,1000,nullptr);
    }
    config.set(name,owned);
    if (!machine) config.set(L"PathOwner",owned.empty()?L"":sid);
}

static Str shellFolder(int id)
{
    wchar_t path[MAX_PATH];
    check(SUCCEEDED(SHGetFolderPathW(nullptr,id,nullptr,0,path)),L"Cannot find the Windows shell folder.");
    return path;
}
static void validateMenu(const Str &menu)
{
    check(!menu.empty() && menu.size()<=80 && menu.front()!=L'\\' && menu.back()!=L'\\' &&
          menu.find_first_of(L"/:*?\"<>|;%$") == Str::npos, L"Enter a relative Start menu folder.");
    for (size_t pos=0,end;;pos=end+1) {
        end = menu.find(L'\\',pos);
        Str part = menu.substr(pos,end-pos);
        check(!part.empty() && part.back()!=L'.' && part.back()!=L' ' &&
              !same(part,L"Startup"), L"Invalid Start menu subfolder.");
        if (end == Str::npos) break;
    }
}

static void createLink(const Str &file, const Str &exe)
{
    IShellLinkW *link = nullptr;
    IPersistFile *persist = nullptr;
    HRESULT hr = CoCreateInstance(CLSID_ShellLink,nullptr,CLSCTX_INPROC_SERVER,
                                  IID_IShellLinkW,(void**)&link);
    if (SUCCEEDED(hr)) hr = link->SetPath(exe.c_str());
    if (SUCCEEDED(hr)) hr = link->SetWorkingDirectory(L"%USERPROFILE%");
    if (SUCCEEDED(hr)) hr = link->QueryInterface(IID_IPersistFile,(void**)&persist);
    if (SUCCEEDED(hr)) hr = persist->Save(file.c_str(), TRUE);
    if (persist) persist->Release();
    if (link) link->Release();
    check(SUCCEEDED(hr),L"Cannot create shortcut " + file);
}

enum { X86 = 8, X64 = 16, ARM64Driver = 128 };
static const wchar_t *folder(int arch)
{
    return arch==ARM64Driver ? L"arm64" : arch==X64 ? L"x64" : L"x86";
}
enum { Desktop = 1, Menu = 2, Machine = 4, User = 8, Prefer32 = 16 };
struct Tool { int bit; const wchar_t *exe, *label; };
static const Tool tools[] = {{1,L"sqlite3.exe",L"SQLite console"},
    {1,L"cis-snapshot.exe",L"SQLite snapshots"},
    {2,L"cis-dbc-gui.exe",L"DBC converter"}, {4,L"cis-dbc.exe",L"DBC command line"}};

static void integrate(const Key &config, const Str &root, int selected, int flags, const Str &menu)
{
    if (!(selected & 7)) flags = 0;
    if (flags & Menu) validateMenu(menu);
    int preferred = selected & ARM64Driver ? ARM64Driver : X64;
    if ((selected & X86) && (!(selected & preferred) || (flags & Prefer32))) preferred = X86;
    Str path = root + L"\\" + folder(preferred);
    updatePath(config, true, flags & Machine ? path : L"");
    updatePath(config, false, flags & User ? path : L"");
    for (auto location : {Desktop,Menu}) {
        Str dir;
        if (location & flags) {
            dir = location==Desktop ? shellFolder(CSIDL_COMMON_DESKTOPDIRECTORY) :
                  shellFolder(CSIDL_COMMON_PROGRAMS) + L"\\" + menu;
            safeFolder(dir);
            if (attr(dir) == INVALID_FILE_ATTRIBUTES) {
                check(SHCreateDirectoryExW(nullptr,dir.c_str(),nullptr)==ERROR_SUCCESS,
                      L"Cannot create " + dir);
                if (location==Menu) config.set(L"CreatedMenu",dir);
            }
        }
        for (int arch : {ARM64Driver,X64,X86}) for (auto &tool : tools) {
            Str bits = folder(arch);
            Str name = std::to_wstring(location*100+arch+tool.bit);
            if (same(tool.exe,L"cis-snapshot.exe")) name += L"Snapshot";
            Str link = config.get(name);
            Str wanted = dir.empty() || !(selected & arch) || !(selected & tool.bit) ?
                L"" : dir + L"\\" + tool.label + L" (CIS " + bits + L").lnk";
            if (!link.empty()) {
                safeFolder(link.substr(0, link.rfind(L'\\')));
                if (attr(link)!=INVALID_FILE_ATTRIBUTES) {
                    if (same(link,wanted)) continue;
                    if (hashFile(link)==config.get(name+L"Hash"))
                        check(DeleteFileW(link.c_str()),L"Cannot remove " + link);
                }
                config.set(name,L"");
            }
            if (!wanted.empty()) {
                check(attr(wanted)==INVALID_FILE_ATTRIBUTES,L"Shortcut already exists: " + wanted);
                createLink(wanted,root + L"\\" + bits + L"\\" + tool.exe);
                config.set(name+L"Hash",hashFile(wanted));
                config.set(name,wanted);
            }
        }
    }
    Str created = config.get(L"CreatedMenu");
    if (!(flags & Menu) && !created.empty()) {
        RemoveDirectoryW(created.c_str()); // Nonempty folders belong to the user.
        config.set(L"CreatedMenu",L"");
    }
    config.set(L"Flags",std::to_wstring(flags));
    config.set(L"Menu",menu);
}

static bool required(const Str &file,int mask)
{
    if (!mask) return false;
    if (file == L"DBC.md" || file == L"EXPAT-LICENSE.txt") return mask & 6;
    auto sep = file.find(L'\\');
    if (sep == Str::npos) return true;
    Str dir = file.substr(0,sep);
    int arch = dir==L"arm64" ? ARM64Driver : dir==L"x64" ? X64 : X86;
    if (!(mask & arch)) return false;
    for (auto &tool:tools) if (file.substr(sep+1)==tool.exe) return mask & tool.bit;
    return true;
}
static bool emptyDir(const Str &name, bool allowArch=false)
{
    if (attr(name)==INVALID_FILE_ATTRIBUTES) return true;
    WIN32_FIND_DATAW data;
    HANDLE h = FindFirstFileW((name+L"\\*").c_str(), &data);
    if (h == INVALID_HANDLE_VALUE) return GetLastError()==ERROR_FILE_NOT_FOUND;
    bool empty = true;
    do {
        if (wcscmp(data.cFileName,L".") && wcscmp(data.cFileName,L"..")) {
            Str part=data.cFileName;
            if (allowArch && (part==L"x86" || part==L"x64" || part==L"arm64") &&
                (data.dwFileAttributes & (FILE_ATTRIBUTE_DIRECTORY|FILE_ATTRIBUTE_REPARSE_POINT))
                    ==FILE_ATTRIBUTE_DIRECTORY && emptyDir(name+L"\\"+part)) continue;
            empty=false;
            break;
        }
    } while (FindNextFileW(h,&data));
    DWORD last=GetLastError();
    FindClose(h);
    return empty && last==ERROR_NO_MORE_FILES;
}
// Only remove empty, known directories. Unknown contents always survive.
static void tidy(const Str &root, int before, int after, Retry retry)
{
    safeFolder(root);
    for (int bit : {int(X86),int(X64),int(ARM64Driver),0}) {
        if (bit ? !(before & bit) || (after & bit) : after!=0) continue;
        Str path=bit ? root+L"\\"+folder(bit) : root;
        while (attr(path)!=INVALID_FILE_ATTRIBUTES && emptyDir(path)) {
            if (RemoveDirectoryW(path.c_str())) break;
            DWORD error=GetLastError();
            if (error==ERROR_FILE_NOT_FOUND || error==ERROR_PATH_NOT_FOUND ||
                error==ERROR_DIR_NOT_EMPTY) break;
            retry.busy(path,error,true);
        }
    }
}

static void unlocked(const Str &path, Retry retry)
{
    for (;;) {
        check(!(attr(path)&FILE_ATTRIBUTE_DIRECTORY),L"Unexpected file type: "+path);
        HANDLE h=CreateFileW(path.c_str(),DELETE,0,nullptr,OPEN_EXISTING,FILE_FLAG_OPEN_REPARSE_POINT,nullptr);
        if (h!=INVALID_HANDLE_VALUE) { CloseHandle(h); return; }
        retry.busy(path,GetLastError());
    }
}

// A process can open a file after preflight. Recheck identity on every
// retry, including the final deletion after the registration has gone.
static void changeFile(const Str &root, const Str &path, const Str &digest,
                       bool stage, Retry retry)
{
    for (;;) {
        safeFolder(root);
        attr(path.substr(0,path.rfind(L'\\')));
        check(!digest.empty() && hashFile(path,retry)==digest,L"Changed file preserved: "+path);
        const Str pending=path+L".cis-remove";
        if (stage ? MoveFileW(path.c_str(),pending.c_str())
                  : DeleteFileW(path.c_str())) return;
        retry.busy(path,GetLastError());
    }
}

static void stagedFile(const Str &root, const Str &name, bool stage, Retry retry)
{
    Key config(HKEY_LOCAL_MACHINE,state,0);
    check(same(config.get(L"Root"),root),L"Missing setup inventory.");
    for (const auto &f:inventory) if (name==f.name) {
        changeFile(root,root+L"\\"+name+(stage ? L"" : L".cis-remove"),config.get(name),stage,retry);
        return;
    }
    throw Str(L"Unknown installation file.");
}

static void forget()
{
    LONG result = RegDeleteKeyW(HKEY_LOCAL_MACHINE,state);
    check(!result || result == ERROR_FILE_NOT_FOUND,L"Cannot clear setup inventory.");
}
static void removeKey(const Str &path, REGSAM view)
{
    LONG rc = RegDeleteKeyExW(HKEY_LOCAL_MACHINE,path.c_str(),view,0);
    check(!rc || rc==ERROR_FILE_NOT_FOUND, L"Cannot remove " + path);
}
static int number(const Str &text) { return _wtoi(text.c_str()); }

static bool inspect(const Str &root, Retry retry, bool setup, bool initial, int selected)
{
    safeFolder(root);
    Key config(HKEY_LOCAL_MACHINE,state,0);
    Str location = config.get(L"Root");
    check(location.empty() || same(location,root), L"Existing setup inventory points to " + location);
    Key app(HKEY_LOCAL_MACHINE,product,native());
    Str oldVersion = app.get(L"DisplayVersion");
    DWORD components=0, size=sizeof(components), type=0;
    if (app.key) {
        check(same(app.get(L"InstallLocation"),root) &&
              app.get(L"DisplayName")==L"SQLite3 ODBC CIS fork" &&
              same(app.get(L"UninstallString"),L"\""+root+L"\\uninstall.exe\""),
              L"Unrecognized installation. Check Installed apps.");
        check(!RegQueryValueExW(app.key,L"Components",nullptr,&type,(BYTE*)&components,&size)
              && type==REG_DWORD && ((components>=8 && components<=31) ||
                 (components>=128 && components<=143 && hostMachine()==IMAGE_FILE_MACHINE_ARM64)),
              L"Invalid CIS component record.");
    }
    if (attr(root)!=INVALID_FILE_ATTRIBUTES) {
        attr(root+L"\\arm64");
        attr(root+L"\\x64");
        attr(root+L"\\x86");
    }
    bool repair = (!app.key && (!location.empty() || !emptyDir(root))) ||
                  (app.key && oldVersion!=CIS_VERSION);
    std::vector<std::pair<Str,Str>> files;
    for (const auto &f:inventory) {
        Str path = root + L"\\" + f.name;
        bool expected = required(f.name,components);
        for (int pending=0;pending<=1;pending++) {
            Str file = path + (pending ? L".cis-remove" : L"");
            if (attr(file)==INVALID_FILE_ATTRIBUTES) {
                if (expected && !pending) repair=true;
                continue;
            }
            Str digest = hashFile(file,retry);
            bool recognized = !location.empty() && config.get(f.name)==digest;
            if (!recognized && location.empty())
                recognized = digest==f.stable || digest==f.rc1 || digest==f.release10;
            check(recognized, L"Unverified file. Nothing will be removed: " + file);
            files.emplace_back(file,digest);
            if (pending || !expected) repair=true;
        }
    }
    if (!repair) {
        // Check only the files selected for removal, before the first rename.
        if (!setup && !initial && retry.interactive) {
            for (const auto &f:inventory)
                if (required(f.name,components) && !required(f.name,selected))
                    unlocked(root+L"\\"+f.name,retry);
        }
        return false;
    }
    check(!app.key || oldVersion==CIS_VERSION || (setup && (oldVersion==L"0.8.0" ||
          oldVersion==L"0.9.0-rc.1" || oldVersion==L"0.10.0")),
          L"Use the installed version to run its own uninstaller.");
    check(retry.interactive && (setup || (initial && !location.empty())),
          L"Run interactive setup to review the existing installation.");
    bool emptyFolders=!app.key && location.empty() && files.empty() && emptyDir(root,true);
    check(emptyFolders || !files.empty() || app.key || !location.empty(),
          L"Other files are preserved. Choose an empty directory or move your files and click Next.");
    check(emptyFolders || app.key || !location.empty() ||
          same(root.substr(root.rfind(L'\\')+1),L"SQLiteODBC-CIS") ||
          std::any_of(files.begin(), files.end(),
        [](const auto &f){return f.first.find(L"sqlite3odbc-cis.dll")!=Str::npos ||
                                  f.first.find(L"uninstall.exe")!=Str::npos ||
                                  f.first.find(L".cis-remove")!=Str::npos;}),
          L"Cannot identify an interrupted CIS removal. Choose an empty folder.");
    // Refuse mixed registrations. A missing view is possible after a partial removal.
    std::vector<REGSAM> views;
    for (auto view : {KEY_WOW64_32KEY,KEY_WOW64_64KEY}) {
        if (view==KEY_WOW64_64KEY && !is64()) continue;
        const bool arm = (components & ARM64Driver) ||
            (!app.key && hostMachine()==IMAGE_FILE_MACHINE_ARM64 &&
             !config.get(L"arm64\\sqlite3odbc-cis.dll").empty() && config.get(L"x64\\sqlite3odbc-cis.dll").empty());
        Str dll=root+L"\\"+folder(view==KEY_WOW64_64KEY ? (arm ? ARM64Driver : X64) : X86)
                +L"\\sqlite3odbc-cis.dll";
        Key key(HKEY_LOCAL_MACHINE,Str(odbc)+driver,view);
        Key list(HKEY_LOCAL_MACHINE,Str(odbc)+L"ODBC Drivers",view);
        Str entry=list.get(driver);
        check((key.key && same(key.get(L"Driver"),dll) && same(key.get(L"Setup"),dll)
               && (entry.empty() || entry==L"Installed")) || (!key.key && entry.empty()),
              L"Unexpected ODBC registration. No cleanup performed.");
        if (key.key) {
            check(app.key || !location.empty() || std::any_of(files.begin(),files.end(),
                [&](const auto &f){return same(f.first,dll) || same(f.first,dll+L".cis-remove");}),
                L"Cannot verify ownership of the ODBC registration.");
            views.push_back(view);
        }
    }
    Str prompt=emptyFolders ? L"Remove empty CIS architecture folders in:\n\n"+root+L"?" :
        L"An older or incomplete SQLite ODBC CIS installation was found in:\n\n"+root+
        L"\n\nCompletely remove its verified components and ODBC registrations now? "
        L"Close all clients first. Drivers will be unavailable until setup completes. "
        L"DSNs, databases and unrelated files are kept. Cancelling the next wizard will not restore the old version.";
    check(MessageBoxW(retry.owner,prompt.c_str(),L"Remove existing SQLite ODBC CIS components?",
            MB_YESNO|MB_ICONWARNING|MB_DEFBUTTON2)==IDYES,L"Cleanup cancelled. No files changed.");
    // Check for locked files before removing any registration.
    for (const auto &f:files) unlocked(f.first,retry);
    for (const auto &f:files)
        check(hashFile(f.first,retry)==f.second,L"Changed file preserved: "+f.first);
    if (config.key) {
        Key write(HKEY_LOCAL_MACHINE,state,0,true);
        integrate(write,root,0,0,L"");
    }
    for (auto view:views) {
        Key list(HKEY_LOCAL_MACHINE,Str(odbc)+L"ODBC Drivers",view,true);
        list.set(driver,L"",REG_NONE);
        removeKey(Str(odbc)+driver,view);
    }
    for (const auto &f:files)
        changeFile(root,f.first,f.second,false,retry);
    if (app.key) removeKey(product,native());
    tidy(root,X86|X64|ARM64Driver,0,retry);
    if (config.key) forget();
    return true;
}

// The inventory remains available until the last staged file is deleted.
static void apply(const Str &root, int old, int selected, int flags, const Str &menu)
{
    Key config(HKEY_LOCAL_MACHINE,state,0,true);
    int previous=number(config.get(L"Flags"));
    Str group=config.get(L"Menu");
    check(!old || same(config.get(L"Root"),root),L"Missing setup inventory.");
    try {
        config.set(L"Root",root);
        for (const auto &f:inventory) {
            if (!required(f.name,selected)) continue;
            Str digest=hashFile(root+L"\\"+f.name);
            if (required(f.name,old))
                check(digest==config.get(f.name), L"Changed installed file.");
            else config.set(f.name,digest);
        }
        integrate(config,root,selected,flags,menu);
    } catch (...) {
        integrate(config,root,old,previous,group);
        if (!old) forget();
        throw;
    }
}

// NSIS Unicode stack ABI. Always return one string: OK or a user-facing error.
struct Stack { Stack *next; wchar_t text[1]; };
extern "C" __declspec(dllexport) void __cdecl Run(HWND owner, int capacity, wchar_t *, Stack **stack, void *)
{
    Str result=L"OK";
    HRESULT init=CoInitialize(nullptr);
    try {
        auto pop = [&]() {
            Stack *s=*stack;
            check(s!=nullptr,L"Missing setup argument.");
            Str text(s->text);
            *stack=s->next;
            GlobalFree(s);
            return text;
        };
        Str action=pop(), root=pop(), a=pop(), b=pop(), c=pop(), d=pop();
        if (action==L"host") {
            switch (hostMachine()) {
            case IMAGE_FILE_MACHINE_AMD64: result=L"x64"; break;
            case IMAGE_FILE_MACHINE_ARM64: result=L"arm64"; break;
            case IMAGE_FILE_MACHINE_I386: result=L"x86"; break;
            default: throw Str(L"Unsupported native Windows architecture.");
            }
        } else if (action==L"option") {
            int argc=0;
            LPWSTR *argv = CommandLineToArgvW(GetCommandLineW(), &argc);
            check(argv!=nullptr, L"Cannot read setup arguments.");
            for (int i=1; i<argc; ++i) {
                if (!_wcsnicmp(argv[i], a.c_str(), a.size()))
                    result=Str(L"=")+(argv[i]+a.size());
            }
            LocalFree(argv);
            check(result.size()<size_t(capacity), L"Setup argument too long.");
            if (a==L"/CISDIR=" && result!=L"OK") safeFolder(result.substr(1));
        } else if (action==L"inspect") {
            if (inspect(root,{owner,a==L"1"},b==L"1",c.empty(),number(d)) && b!=L"1") result=L"Removed";
        } else if (action==L"stage" || action==L"purge") {
            stagedFile(root,b,action==L"stage",{owner,a==L"1"});
        } else if (action==L"tidy") {
            tidy(root,number(b),number(c),{owner,a==L"1"});
        } else if (action==L"folder") {
            safeFolder(root);
            check(emptyDir(root),L"Other files remain. Choose an empty folder or move your files and click Next.");
        } else if (action==L"menu") validateMenu(d);
        else if (action==L"apply") apply(root,number(a),number(b),number(c),d);
        else if (action==L"forget") forget();
        else check(false,L"Unknown installer operation.");
    } catch (const Str &error) { result=error; }
      catch (...) { result=L"Cannot update Windows integration."; }
    if (SUCCEEDED(init)) CoUninitialize();
    Stack *s=(Stack*)GlobalAlloc(GPTR,sizeof(Stack)+capacity*sizeof(wchar_t));
    if (!s) return;
    lstrcpynW(s->text,result.c_str(),capacity);
    s->next=*stack;
    *stack=s;
}
