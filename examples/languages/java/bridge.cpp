// Verification pending on Windows and macOS. Generate ReadDemo.h with javac -h.
#include "ReadDemo.h"
#include "../cpp/reader.hpp"

JNIEXPORT jstring JNICALL Java_ReadDemo_readLabel(JNIEnv *env, jclass)
{
    try {
        Label label;
        size_t units = readLabel(label);
        jchar text[64];
        for (size_t i = 0; i < units; ++i) text[i] = (jchar)label[i];
        return env->NewString(text, (jsize)units);
    } catch (const char *failure) {
        jclass error = env->FindClass("java/lang/IllegalStateException");
        if (error) env->ThrowNew(error, failure);
        return NULL;
    }
}
