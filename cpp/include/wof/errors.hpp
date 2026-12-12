#pragma once

#include <stdexcept>
#include <string>

namespace wof {

/// The reason an operation failed. The values are the status codes of the C API (wof.h).
enum class Status : int {
    Ok = 0,
    NullPointer = 1,
    InvalidArgument = 2,
    BufferTooSmall = 3,
    NoWheel = 4,
    RngFailure = 5,
    OutOfMemory = 6,
    Internal = 7,
};

/// Every error thrown by the game engine. The C API turns it into its status code, so no
/// exception ever crosses the library boundary.
class Error : public std::runtime_error {
public:
    Error(Status status, const std::string &message)
        : std::runtime_error(message), m_status(status) {
    }

    [[nodiscard]] Status status() const noexcept {
        return m_status;
    }

private:
    Status m_status;
};

} // namespace wof
