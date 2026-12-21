// Conservative Boolean simulation of a bounded AIGER safety model.
// Each bit of a word is a held-parameter assignment. Zero/one masks
// overapproximate free inputs and uninitialized latches independently.
#include <array>
#include <cstdint>
#include <deque>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_map>
#include <unordered_set>
#include <vector>

struct Bits {
    std::uint64_t zero;
    std::uint64_t one;

    bool operator==(const Bits &other) const {
        return zero == other.zero && one == other.one;
    }
};

constexpr Bits zero{~std::uint64_t{0}, 0};
constexpr Bits one{0, ~std::uint64_t{0}};
constexpr Bits unknown{~std::uint64_t{0}, ~std::uint64_t{0}};

struct Latch {
    unsigned literal;
    unsigned next;
    unsigned init;
};

struct Gate {
    unsigned literal;
    unsigned left;
    unsigned right;
};

struct PossibleViolation {};

using State = std::vector<Bits>;

struct StateHash {
    std::size_t operator()(const State &state) const {
        std::size_t hash = 0;
        for (const auto &bit : state) {
            for (const auto mask : {bit.zero, bit.one}) {
                hash ^= std::hash<std::uint64_t>{}(mask) + 0x9e3779b9 + (hash << 6) + (hash >> 2);
            }
        }
        return hash;
    }
};

std::vector<unsigned> read_line(std::istream &input) {
    std::string text;
    if (!std::getline(input, text)) {
        throw std::runtime_error("Incomplete AIGER file");
    }
    std::istringstream line(text);
    std::vector<unsigned> values;
    unsigned value;
    while (line >> value) {
        values.push_back(value);
    }
    if (!line.eof()) {
        throw std::runtime_error("Invalid AIGER row");
    }
    return values;
}

Bits get(const std::vector<Bits> &values, unsigned literal) {
    const Bits value = values[literal / 2];
    return literal % 2 ? Bits{value.one, value.zero} : value;
}

unsigned input_constraint(unsigned literal, const std::vector<Gate> &drivers) {
    while (literal > 1 && drivers[literal / 2].literal != 0) {
        const auto &gate = drivers[literal / 2];
        if (gate.left != 1 && gate.right != 1) {
            throw std::runtime_error("Constraint is not an input literal");
        }
        literal = (gate.left == 1 ? gate.right : gate.left) ^ (literal & 1);
    }
    return literal;
}

int main(int argc, char **argv) {
    try {
        if (argc < 4) {
            throw std::runtime_error("Usage: check_aig model.aag bound parameter-latch...");
        }
        std::ifstream file(argv[1]);
        std::string header;
        std::getline(file, header);
        std::istringstream fields(header);
        std::string format;
        unsigned max_var, input_count, latch_count, output_count, gate_count;
        unsigned bad_count, constraint_count, justice_count, fairness_count;
        if (!(fields >> format >> max_var >> input_count >> latch_count >> output_count
              >> gate_count >> bad_count >> constraint_count >> justice_count >> fairness_count)
            || format != "aag" || output_count || justice_count || fairness_count || !bad_count) {
            throw std::runtime_error("Expected an ASCII AIGER safety model without outputs");
        }
        const std::string mode(argv[2]);
        const bool closure = mode.rfind("close:", 0) == 0;
        const unsigned bound = closure ? 0 : std::stoul(mode);
        const unsigned choice_input = closure ? std::stoul(mode.substr(6)) + 1 : 0;
        std::vector<unsigned> parameter_indices;
        std::vector<unsigned> forget_indices;
        std::vector<unsigned> key_indices;
        auto *indices = &parameter_indices;
        for (int i = 3; i < argc; ++i) {
            const std::string option(argv[i]);
            if (option == "--forget") {
                indices = &forget_indices;
            } else if (option == "--key") {
                indices = &key_indices;
            } else {
                indices->push_back(std::stoul(option));
            }
        }
        if (parameter_indices.size() > 16
            || (!closure && (!forget_indices.empty() || !key_indices.empty()))) {
            throw std::runtime_error("Unsupported parameter or abstraction count");
        }
        const unsigned assignments = 1U << parameter_indices.size();
        std::vector<bool> is_input(max_var + 1);
        auto fresh_node = [max_var](unsigned literal, unsigned expected) {
            if (literal != expected || literal / 2 > max_var) {
                throw std::runtime_error("Noncanonical AIGER node");
            }
        };
        for (unsigned i = 0; i < input_count; ++i) {
            const auto row = read_line(file);
            fresh_node(row.at(0), 2 * (i + 1));
            is_input[row[0] / 2] = true;
        }
        std::vector<Latch> latches;
        for (unsigned i = 0; i < latch_count; ++i) {
            const auto row = read_line(file);
            fresh_node(row.at(0), 2 * (input_count + i + 1));
            const unsigned init = row.size() == 3 ? row[2] : 0;
            if (row.size() < 2 || row.size() > 3 || row[1] / 2 > max_var
                || (init > 1 && init != row[0])) {
                throw std::runtime_error("Unsupported latch row");
            }
            latches.push_back({row[0], row[1], init});
        }
        std::vector<unsigned> bad;
        std::vector<unsigned> constraints;
        for (unsigned i = 0; i < bad_count + constraint_count; ++i) {
            const unsigned literal = read_line(file).at(0);
            if (literal / 2 > max_var) {
                throw std::runtime_error("Invalid property literal");
            }
            (i < bad_count ? bad : constraints).push_back(literal);
        }
        std::vector<Gate> gates;
        std::vector<Gate> drivers(max_var + 1);
        for (unsigned i = 0; i < gate_count; ++i) {
            const auto row = read_line(file);
            fresh_node(row.at(0), 2 * (input_count + latch_count + i + 1));
            if (row.size() != 3 || row[1] / 2 >= row[0] / 2 || row[2] / 2 >= row[0] / 2) {
                throw std::runtime_error("Unsupported gate row");
            }
            gates.push_back({row[0], row[1], row[2]});
            drivers[row[0] / 2] = gates.back();
        }
        std::vector<Bits> initial(max_var + 1, unknown);
        initial[0] = zero;
        for (const unsigned constraint : constraints) {
            const unsigned literal = input_constraint(constraint, drivers);
            if (literal == 1) {
                continue;
            }
            if (!is_input[literal / 2]) {
                throw std::runtime_error("Non-input constraint would require more than simulation");
            }
            const Bits required = literal % 2 ? zero : one;
            if (!(initial[literal / 2].zero & required.zero)
                && !(initial[literal / 2].one & required.one)) {
                throw std::runtime_error("Contradictory constraints");
            }
            initial[literal / 2] = required;
        }
        for (const auto &latch : latches) {
            initial[latch.literal / 2] = latch.init == 0 ? zero : latch.init == 1 ? one : unknown;
        }
        if (closure && (choice_input > input_count || !(initial[choice_input] == unknown))) {
            throw std::runtime_error("Closure choice is not an unconstrained input");
        }
        std::vector<bool> enumerated(latch_count);
        std::vector<unsigned> parameter_nodes;
        for (const unsigned index : parameter_indices) {
            const auto &latch = latches.at(index);
            if (enumerated[index] || latch.next != latch.literal || latch.init != latch.literal) {
                throw std::runtime_error("Parameter is not a distinct free self-held latch");
            }
            enumerated[index] = true;
            parameter_nodes.push_back(latch.literal / 2);
        }
        for (const unsigned index : forget_indices) {
            if (enumerated.at(index)) {
                throw std::runtime_error("Cannot forget an enumerated parameter");
            }
        }
        for (unsigned offset = 0; offset < assignments; offset += 64) {
            const unsigned width = assignments - offset < 64 ? assignments - offset : 64;
            const auto mask = width == 64 ? ~std::uint64_t{0} : (std::uint64_t{1} << width) - 1;
            std::vector<Bits> values = initial;
            std::vector<Bits> next(latch_count);
            for (unsigned bit = 0; bit < parameter_nodes.size(); ++bit) {
                std::uint64_t ones = 0;
                for (unsigned column = 0; column < width; ++column) {
                    if ((offset + column) & (1U << bit)) {
                        ones |= std::uint64_t{1} << column;
                    }
                }
                values[parameter_nodes[bit]] = {~ones, ones};
            }
            auto evaluate = [&](unsigned step) {
                for (const auto &gate : gates) {
                    const Bits lhs = get(values, gate.left);
                    const Bits rhs = get(values, gate.right);
                    values[gate.literal / 2] = {lhs.zero | rhs.zero, lhs.one & rhs.one};
                }
                for (const unsigned constraint : constraints) {
                    const Bits truth = get(values, constraint);
                    if ((truth.zero & mask) || (truth.one & mask) != mask) {
                        throw std::runtime_error("Constraint is not true on every represented path");
                    }
                }
                for (unsigned i = 0; i < bad.size(); ++i) {
                    const Bits violation = get(values, bad[i]);
                    if (violation.one & mask) {
                        std::cerr << "Inconclusive at frame " << step << ", property " << i
                                  << ", assignment group " << offset
                                  << ", possibly bad mask " << std::hex << (violation.one & mask)
                                  << ", definitely bad mask " << (violation.one & ~violation.zero & mask)
                                  << '\n';
                        throw PossibleViolation{};
                    }
                }
                for (unsigned i = 0; i < latches.size(); ++i) {
                    next[i] = get(values, latches[i].next);
                }
            };
            auto load_state = [&](const State &state) {
                for (unsigned i = 0; i < latches.size(); ++i) {
                    values[latches[i].literal / 2] = state[i];
                }
            };
            if (!closure) {
                for (unsigned step = 0; step <= bound; ++step) {
                    evaluate(step);
                    load_state(next);
                }
                continue;
            }
            // Each visited cube overapproximates its concrete states. Both
            // values of the controller choice are explored from every cube.
            // Forgetting a latch only adds concrete states to that cube.
            // A partitioned join only enlarges cubes with the same key.
            std::unordered_set<State, StateHash> visited;
            std::unordered_map<State, State, StateHash> joined;
            std::deque<const State *> pending;
            std::unordered_set<const State *> queued;
            for (unsigned i = 0; i < latches.size(); ++i) {
                next[i] = values[latches[i].literal / 2];
            }
            auto enqueue = [&] {
                for (const unsigned index : forget_indices) {
                    next[index] = unknown;
                }
                const State *candidate = nullptr;
                if (key_indices.empty()) {
                    auto [entry, fresh] = visited.insert(next);
                    if (fresh) {
                        candidate = &*entry;
                    }
                } else {
                    State key;
                    for (const unsigned index : key_indices) {
                        key.push_back(next.at(index));
                    }
                    auto [entry, fresh] = joined.try_emplace(std::move(key), next);
                    if (fresh) {
                        candidate = &entry->second;
                    } else {
                        auto &cube = entry->second;
                        for (unsigned i = 0; i < cube.size(); ++i) {
                            const Bits merged{cube[i].zero | next[i].zero, cube[i].one | next[i].one};
                            if (!(merged == cube[i])) {
                                cube[i] = merged;
                                candidate = &cube;
                            }
                        }
                    }
                }
                if (visited.size() + joined.size() > 10000) {
                    throw std::runtime_error("Closure exceeded its abstract state budget");
                }
                if (candidate && queued.insert(candidate).second) {
                    pending.push_back(candidate);
                }
            };
            enqueue();
            unsigned processed = 0;
            while (!pending.empty()) {
                const State state = *pending.front();
                queued.erase(pending.front());
                pending.pop_front();
                for (const Bits choice : {zero, one}) {
                    load_state(state);
                    values[choice_input] = choice;
                    evaluate(processed);
                    enqueue();
                }
                if (++processed > 100000) {
                    throw std::runtime_error("Closure exceeded its transition budget");
                }
            }
            std::cout << "Closed assignments " << offset << " through " << offset + width - 1
                      << " with " << processed << " abstract states\n";
        }
        if (closure) {
            std::cout << "PASS: " << assignments << " assignments, closed reachable set, "
                      << bad_count << " properties\n";
        } else {
            std::cout << "PASS: " << assignments << " assignments, " << bound + 1
                      << " frames, " << bad_count << " properties\n";
        }
    } catch (const PossibleViolation &) {
        return 2;
    } catch (const std::exception &error) {
        std::cerr << error.what() << '\n';
        return 1;
    }
}
