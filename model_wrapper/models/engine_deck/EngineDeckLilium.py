"""
INTERPOLATION TOOL internally in Flight Mechanics - Aerodynamics to interpolate the provided EngineDeck for preliminary analysis and setup of CFD simulations

NOTE: This is not the official use of the EngineDeck, which is owned by the Modelling team and implemented in MATLAB/SIMULINK

Use:
0) Create an object by passing in the complete path to the engine deck csv file
1) evaluate condition in engine deck use:
        query_by_rpm(self, pressure_altitude, isa_delta, eas, delta_van, rpm)
        query_by_mfr(self, pressure_altitude, isa_delta, eas, delta_van, mfr)
        OUTPUTS: the funciton returns a Dictionary with 2 keys:
            Mass_Flow__kg_s => Engine Mass Flow Rate (in kg/s)
            Ttot_St5__K => total temperature at station 5 [K]      
"""

import numpy as np
from scipy import interpolate
import pandas as pd
import scipy.optimize as scopt


class Deck:
    """Engine deck interpolator."""
    filename = None  # 'Mk9_Engine_Deck_Release1.1_Extra_Losses_Included.csv'

    pressure_target, deltaISA_target = 0, 0

    # Data frame
    df = None
    
    # Axis ranges
    RPM_items = None
    Vel_items = None
    Altitude_items = None
    dISA_items = None
    VAN_items = None
    A = None
    B = None
    C = None
    D = None
    E = None
    
    # Model definitions
    arr_tstd = None
    arr_mfr = None
    arr_ttot5 = None
    arr_power = None
    arr_eff25 = None

    # functions definitions
    def __init__(self, filename, pressure_altitude=0.0, deltaISA=0.0, xh=0.189, zh=0.172):
        self.filename = filename# f'admt_api/enginedecks/{filename}.csv'

        # Set pressure altitude and ISA
        self.pressure_target = pressure_altitude
        self.deltaISA_target = deltaISA

        # Initialize engine deck
        self.df = self._readcsv(self.filename)
        self._bootstrap()
        self._read_array()

    def _readcsv(self, filename):
        df = pd.read_csv(filename)
        return df

    def _bootstrap(self):
        self.A=self.df['RPM__rev_min'].unique()
        self.B=self.df['EAS__m_s'].unique()
        self.C=self.df['Pressure_Altitude__m'].unique()
        self.D=self.df['ISA_Delta__K'].unique()
        self.E=self.df['delta_VAN__deg'].unique()
        # print(self.A,self.B, self.C,self.D, self.E)

        self.RPM_items = len(self.A)
        self.Vel_items = len(self.B)
        self.Altitude_items = len(self.C)
        self.dISA_items = len(self.D)
        self.VAN_items = len(self.E)
    
    def _create_array(self, flatval):

        arr_out = np.empty([self.Altitude_items, self.dISA_items, self.Vel_items, self.VAN_items, self.RPM_items], dtype=float)

        v = 0
        for a in range(0, self.Altitude_items):
            for b in range(0, self.dISA_items):
                for c in range(0, self.Vel_items):
                    for d in range(0, self.VAN_items):
                        for e in range(0, self.RPM_items):
                            arr_out[a][b][c][d][e] = flatval[v]
                            v += 1
        return arr_out

    def _read_array(self):
        self.arr_tstd = self._create_array(self.df['Standard_Thrust__N'].values)
        self.arr_mfr = self._create_array(self.df['Mass_Flow__kg_s'].values)
        self.arr_ttot5 = self._create_array(self.df['Ttot_St5__K'].values)
        self.arr_power = self._create_array(self.df['Shaft_Power__W'].values)
        self.arr_eff25 = self._create_array(self.df['IsentropicEfficiency25'].values)

        return

    def _interpolate(self, xi, arr_out):
        #MQ modification 21/12. Just allow extrapolation for the purpose of Flap deck assessment.
        val = interpolate.interpn((self.C, self.D, self.B, self.E, self.A), arr_out, xi, method='linear',bounds_error=False)
        return val[0]

    def _aux_mfr(self, rpm, mfr_target, VAN_target, Vel_target):
        rpm = _ensure_scalar(rpm)
        xi = ([self.pressure_target, self.deltaISA_target, Vel_target, VAN_target, rpm])
        mfr = self._interpolate(xi, self.arr_mfr) - mfr_target
        return mfr

    def _aux_thrust(self, rpm, thrust_target, VAN_target, Vel_target):
        rpm = _ensure_scalar(rpm)
        xi = ([self.pressure_target, self.deltaISA_target, Vel_target, VAN_target, rpm])
        thrust = self._interpolate(xi, self.arr_tstd) - thrust_target
        return thrust

    def _rpmfrommfr(self, mfr_target, VAN_target, Vel_target):
        root = scopt.fsolve(self._aux_mfr, min(max(self.A)*0.75, 6500), args=(mfr_target, VAN_target, Vel_target),factor=0.2)
        return root[0]

    def _rpmfromthrust(self, thrust_target, VAN_target, Vel_target):
        root = scopt.fsolve(self._aux_thrust, min(max(self.A)*0.75, 6500), args=(thrust_target, VAN_target, Vel_target),factor=0.2)
        return root[0]

    def compute(self, rpm_target, VAN_target, Vel_target):
        """
        rpm_target : float
            Target RPM [1/min]
        VAN_target : float
            Target VAN angle [deg]
        Vel_target : float
            Target equivalent airspeed [m/s]
        
        Returns
        -------
        tuple(float)
            RPM [1/min], standard thrust [N], Stage 5 total temperature [K], shaft power [W], stage isentropic efficiency [-]
        """
        #rpm = min(13000, rpm_target)
        rpm = rpm_target
        xi = ([self.pressure_target, self.deltaISA_target, Vel_target, VAN_target, rpm])
       
        mfr = self._interpolate(xi, self.arr_mfr)
        tstd = self._interpolate(xi, self.arr_tstd)
        ttot5 = self._interpolate(xi, self.arr_ttot5)
        power = self._interpolate(xi, self.arr_power)
        eff25 = self._interpolate(xi, self.arr_eff25)

        return rpm, tstd, mfr, ttot5, power, eff25

    def compute_ISA(self, rpm_target, VAN_target, Vel_target, pressure_target, deltaISA_target):
        #rpm = min(13000, rpm_target)
        rpm = rpm_target
        xi = ([pressure_target, deltaISA_target, Vel_target, VAN_target, rpm])
       
        mfr = self._interpolate(xi, self.arr_mfr)
        tstd = self._interpolate(xi, self.arr_tstd)
        ttot5 = self._interpolate(xi, self.arr_ttot5)
        power = self._interpolate(xi, self.arr_power)
        eff25 = self._interpolate(xi, self.arr_eff25)

        return rpm, tstd, mfr, ttot5, power, eff25

    def compute_inverse_mfr(self, mfr_target, VAN_target, Vel_target):
        """
        mfr_target : float
            Mass flow rate target [kg/s]
        VAN_target : float
            Target VAN angle [deg]
        Vel_target : float
            Target equivalent airspeed [m/s]
        
        Returns
        -------
        tuple(float)
            RPM [1/min], standard thrust [N], Stage 5 total temperature [K], shaft power [W], stage isentropic efficiency [-]
        """
        rpm =  self._rpmfrommfr(mfr_target, VAN_target, Vel_target)
        xi = ([self.pressure_target, self.deltaISA_target, Vel_target, VAN_target, rpm])
        tstd = self._interpolate(xi, self.arr_tstd)
        mfr = self._interpolate(xi, self.arr_mfr)
        ttot5 = self._interpolate(xi, self.arr_ttot5)
        power = self._interpolate(xi, self.arr_power)
        eff25 = self._interpolate(xi, self.arr_eff25)

        return rpm, tstd, mfr, ttot5, power, eff25

    def compute_inverse_thrust(self, thrust_target, VAN_target, Vel_target):
        """
        mfr_target : float
            Standard thrust target [N]
        VAN_target : float
            Target VAN angle [deg]
        Vel_target : float
            Target equivalent airspeed [m/s]
        
        Returns
        -------
        tuple(float)
            RPM [1/min], standard thrust [N], Stage 5 total temperature [K], shaft power [W], stage isentropic efficiency [-]
        """
        rpm = self._rpmfromthrust(thrust_target, VAN_target, Vel_target)
        xi = ([self.pressure_target, self.deltaISA_target, Vel_target, VAN_target, rpm])
        tstd = self._interpolate(xi, self.arr_tstd)
        mfr = self._interpolate(xi, self.arr_mfr)
        ttot5 = self._interpolate(xi, self.arr_ttot5)
        power = self._interpolate(xi, self.arr_power)
        eff25 = self._interpolate(xi, self.arr_eff25)

        return rpm, tstd, mfr, ttot5, power, eff25

def _ensure_scalar(x):
    if not isinstance(x, (float, int)) and len(x) == 1:
        x = x[0]
    return x