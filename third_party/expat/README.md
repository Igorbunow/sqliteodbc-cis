# Expat 2.9.0 for the standalone Windows DBC converter

Unmodified subset of expat/lib and expat/COPYING from libexpat-R_2_9_0.
Archive [Debian upstream source](https://deb.debian.org/debian/pool/main/e/expat/expat_2.9.0.orig.tar.gz),
SHA-256 `6e8ce7b52ebbaa423c59becc7cf1e6875c42e49228c062ac8123c10e700cec27`.
See COPYING for the MIT license. Keep it with each binary distribution.

Only the Windows tools compile these sources. The build configuration
and source list live in cis-fork/tools/dbc. Linux uses system Expat.
The ODBC driver and SQLite shell do not link this library.
