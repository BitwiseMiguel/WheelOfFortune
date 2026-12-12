// The test program links the C API, which needs wof::game_definition(). In the real
// library it comes from cpp/games/<GAME>.cpp; here it is the test definition.

#include "mystic.hpp"

const wof::GameDefinition &wof::game_definition() {
    return test::mystic;
}
