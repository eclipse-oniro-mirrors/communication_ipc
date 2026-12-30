/*
 * Copyright (c) 2025 Huawei Device Co., Ltd.
 * Licensed under the Apache License, Version 2.0 (the "License");
 * you may not use this file except in compliance with the License.
 * You may obtain a copy of the License at
 *
 *     http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing, software
 * distributed under the License is distributed on an "AS IS" BASIS,
 * WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
 * See the License for the specific language governing permissions and
 * limitations under the License.
 */

#include "ipc_utils_ffi.h"

#include <codecvt>

namespace OHOS {
namespace {
constexpr size_t MAX_UTF8_BYTES_PER_UTF16_UNIT = 3;

bool IsValidUtf16(const std::u16string& input)
{
    bool expectLowSurrogate = false;
    for (char16_t unit : input) {
        const bool isLowSurrogate = unit >= 0xDC00 && unit <= 0xDFFF;
        if (isLowSurrogate != expectLowSurrogate) {
            return false;
        }
        expectLowSurrogate = unit >= 0xD800 && unit <= 0xDBFF;
    }
    return !expectLowSurrogate;
}
}

bool DecodeRpcUtf8(const char* input, std::u16string& output)
{
    if (input == nullptr) {
        return false;
    }
    const size_t size = strlen(input);
    if (size == 0) {
        output.clear();
        return true;
    }
    std::codecvt_utf8_utf16<char16_t> converter;
    std::mbstate_t state {};
    const char* inputNext = nullptr;
    char16_t* outputNext = nullptr;
    output.resize(size);
    const auto result = converter.in(state, input, input + size, inputNext,
        output.data(), output.data() + output.size(), outputNext);
    if (result != std::codecvt_base::ok || inputNext != input + size) {
        return false;
    }
    output.resize(outputNext - output.data());
    return IsValidUtf16(output);
}

bool EncodeRpcUtf16(const std::u16string& input, std::string& output)
{
    if (!IsValidUtf16(input) || input.size() > output.max_size() / MAX_UTF8_BYTES_PER_UTF16_UNIT) {
        return false;
    }
    if (input.empty()) {
        output.clear();
        return true;
    }
    std::codecvt_utf8_utf16<char16_t> converter;
    std::mbstate_t state {};
    const char16_t* inputNext = nullptr;
    char* outputNext = nullptr;
    output.resize(input.size() * MAX_UTF8_BYTES_PER_UTF16_UNIT);
    const auto result = converter.out(state, input.data(), input.data() + input.size(), inputNext,
        output.data(), output.data() + output.size(), outputNext);
    if (result != std::codecvt_base::ok || inputNext != input.data() + input.size()) {
        return false;
    }
    output.resize(outputNext - output.data());
    return true;
}

char* MallocCString(const std::string& origin)
{
    if (origin.empty()) {
        return nullptr;
    }
    auto len = origin.length() + 1;
    char* res = static_cast<char*>(malloc(sizeof(char) * len));
    if (res == nullptr) {
        return nullptr;
    }
    return std::char_traits<char>::copy(res, origin.c_str(), len);
}
} // namespace OHOS