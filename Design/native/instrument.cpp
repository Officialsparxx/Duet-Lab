// Offline exciter and filter kernels. Mono buffers, double precision, contiguous. No device I/O.
#include <algorithm>
#include <cmath>
#include <vector>
#include <array>
namespace {
constexpr double pi=3.14159265358979323846;
inline double delayed(const double* wave, int n, double d) {
    // Centered cubic Lagrange. d >= 3, so the newest tap is always in the past.
    const double s=n-d;
    if(s<1.) return 0.;
    const int i=int(s);
    const double f=s-i;
    return (f-1)*(f-2)*((f+1)*wave[i]/2.-f*wave[i-1]/6.)
        + f*(f+1)*((2.-f)*wave[i+1]/2.+(f-1)*wave[i+2]/6.);
}
struct Phase {
    double u{};
    double process(double x,double a) {
        const double y=a*x+u;
        u=x-a*y;
        return y;
    }
};
}
#define API extern "C" __declspec(dllexport)
// The start of a pluck propagates from the pick to the bridge. Changes in effective
// tension stretch the period. A fourth-order dispersion chain, loss and two pickup taps
// provide a controllable electric-string impulse response.
API void stringModel(int n,double sr,const double* driving,const double* pitch,
                     double feedback60,double loss,double disp,double pickup,double neck,
                     double collision,double* wave,double* output) {
    std::array<Phase,4> all{};
    double z1=0.,z2=0.,low=0.,rattle=0.;
    const double delay4=all.size()*(1.-disp)/(1.+disp);
    const double dampingHz=std::exp(-2*pi*loss/sr);
    for(int i=0;i<n;++i) {
        const double period=sr/pitch[i];
        const double d=std::max(4.,period-delay4-dampingHz/(1.-dampingHz));
        double v=delayed(wave,i,d);
        for(auto& st:all) v=st.process(v,disp);
        low+= (1.-dampingHz)*(v-low);
        const double collisionRate=std::max(0.,low-.49);
        const double knock=collision*collisionRate;
        double y=low*std::exp(-6.907755278982137/(feedback60*pitch[i]))-knock;
        rattle=.52*rattle+.48*(knock-z1);
        z1=knock;
        wave[i]=y+driving[i];
        // The two traveling waves cancel at the ends. Two sensing positions model
        // a bridge pickup and a partially mixed neck pickup.
        const double b=delayed(wave,i,std::max(3.,period*pickup));
        const double c=delayed(wave,i,std::max(3.,period*neck));
        const double both=(wave[i]-b)*.58+(wave[i]-c)*.42;
        output[i]=.84*both+.16*z2+.19*rattle;
        z2=both;
    }
}
// TPT state variable filter. Coefficients smoothed by envelope at sample rate.
API void wah(int n,double sr,const double* x,const double* hz,double q,double* out) {
    double ic1=0,ic2=0;
    const double k=1./q;
    for(int i=0;i<n;++i) {
        const double g=std::tan(pi*std::clamp(hz[i]/sr,.00006,.448));
        const double a1=1./(1.+g*(g+k));
        const double v1=a1*(ic1+g*(x[i]-ic2));
        const double v2=ic2+g*v1;
        ic1=2*v1-ic1;
        ic2=2*v2-ic2;
        out[i]=k*v1;
    }
}
// Asymmetric preamp biased by its own recent envelope, followed by sag.
API void iron(int n,double sr,const double* input,double drive,double bias,double sag,double* out) {
    double env=0.,cap=0.;
    const double up=1.-std::exp(-1./(.005*sr));
    const double down=1.-std::exp(-1./(.083*sr));
    const double bleed=1.-std::exp(-2.*pi*39./sr);
    for(int i=0;i<n;++i) {
        const double wet=input[i]*drive;
        const double a=std::abs(wet);
        env+=(a-env)*(a>env?up:down);
        const double b=bias-.19*env;
        const double val=std::tanh(wet/(1.+sag*env)+b)-std::tanh(b);
        cap+=bleed*(val-cap);
        out[i]=(val-cap)/drive;
    }
}