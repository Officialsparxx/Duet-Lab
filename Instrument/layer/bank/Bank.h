#pragma once
namespace carbon {
struct Sample { const char* name; int root; int start; int length; };
inline constexpr Sample bank[] = {
    {"Quick Cut", 24, 0, 35040},
    {"Overtime", 24, 35040, 58080},
    {"Long Way", 24, 93120, 66720},
    {"Cold Steel", 28, 159840, 120480},
    {"Cutlass", 29, 280320, 37536},
    {"Uptown", 36, 317856, 32832},
    {"Dogwood", 33, 350688, 79680},
    {"Side Street", 24, 430368, 71040},
    {"Vise", 31, 501408, 60480},
    {"Skip Trace", 29, 561888, 21792},
    {"Crosswalk", 24, 583680, 40751},
    {"After Hours", 24, 624431, 69701},
    {"Blue Line", 28, 694132, 129304},
    {"Low Elm", 33, 823436, 88851},
    {"Knuckle", 60, 912287, 10800},
    {"Turnpike", 60, 923087, 17760},
    {"Teeth", 60, 940847, 15840},
    {"Tack", 60, 956687, 14880},
    {"Freight", 60, 971567, 29760},
    {"Boxcutter", 60, 1001327, 7872},
    {"Underpass", 60, 1009199, 20640},
};
} // namespace carbon
