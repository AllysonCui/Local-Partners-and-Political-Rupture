* Programs shared by the estimation do-files. Requires require, ftools and
* reghdfe (ssc install require; ssc install ftools; ssc install reghdfe).
version 18
set more off
set varabbrev off
* New variables are stored in double precision (float storage moves ratios
* at category boundaries and the sixth digit of quantiles).
set type double

foreach p in require ftools reghdfe {
    capture which `p'
    if _rc {
        display as error "`p' is required: ssc install `p'"
        exit 199
    }
}

* Numeric identifiers for fixed effects and clusters.
capture program drop setids
program define setids
    capture drop firm_id parent_id nace2_id pc_id
    egen long firm_id = group(bvd)
    egen long parent_id = group(parent)
    egen long nace2_id = group(nace2), missing
    egen long pc_id = group(parent_country), missing
end

* Coefficient, standard error, p-value and 95% interval for one term of the last
* regression. Degrees of freedom are e(df_r): the number of clusters minus one
* under clustered errors.
capture program drop tstat
program define tstat, rclass
    args term
    tempname b se
    scalar `b' = _b[`term']
    scalar `se' = _se[`term']
    * clustered models use G - 1 degrees of freedom, as pyfixest does (reghdfe's
    * e(df_r) is smaller when N - K < G - 1)
    local df = cond(missing(e(N_clust)), e(df_r), e(N_clust) - 1)
    return scalar b = `b'
    return scalar se = `se'
    return scalar df = `df'
    return scalar p = 2*ttail(`df', abs(`b'/`se'))
    return scalar lo = `b' - invttail(`df', .025)*`se'
    return scalar hi = `b' + invttail(`df', .025)*`se'
    return scalar N = e(N)
    return scalar clusters = e(N_clust)
end

* Same quantities for a linear combination, e.g. lcstat
* "(own2022+own2023+own2024)/3".
capture program drop lcstat
program define lcstat, rclass
    args expr
    quietly lincom `expr'
    local df = cond(missing(e(N_clust)), r(df), e(N_clust) - 1)
    return scalar b = r(estimate)
    return scalar se = r(se)
    return scalar p = 2*ttail(`df', abs(r(estimate)/r(se)))
    return scalar lo = r(estimate) - invttail(`df', .025)*r(se)
    return scalar hi = r(estimate) + invttail(`df', .025)*r(se)
    return scalar df = `df'
end

* Companies and co-owned companies in the estimation sample.
capture program drop scount
program define scount, rclass
    syntax [, id(varname) own(varname)]
    if "`id'" == "" local id bvd
    if "`own'" == "" local own owned
    tempvar s t
    quietly gen byte `s' = e(sample)
    quietly bysort `s' `id': gen byte `t' = (_n == 1) & `s'
    quietly count if `t'
    return scalar firms = r(N)
    quietly count if `t' & `own' == 1
    return scalar local_firms = r(N)
end

* Number of distinct values of a variable among the observations marked by an if
* condition.
capture program drop ndistinct
program define ndistinct, rclass
    syntax varname [if]
    marksample touse, strok
    tempvar t
    quietly bysort `touse' `varlist': gen byte `t' = (_n == 1) & `touse'
    quietly count if `t'
    return scalar n = r(N)
end

* Linear probability model with two-digit industry and parent-country
* indicators, clustered by foreign parent. Returns the coefficient on owned and
* the shares of the outcome among co-owned and wholly foreign-owned companies.
capture program drop lpm
program define lpm, rclass
    syntax varname [if] [, extra(varlist)]
    marksample touse
    quietly regress `varlist' owned `extra' i.nace2_id i.pc_id if `touse', ///
        vce(cluster parent_id)
    tstat owned
    foreach k in b se p lo hi N clusters df {
        return scalar `k' = r(`k')
    }
    quietly summarize `varlist' if e(sample) & owned == 1
    return scalar share_co = 100*r(mean)
    return scalar n_co = r(N)
    return scalar local_firms = r(N)
    quietly summarize `varlist' if e(sample) & owned == 0
    return scalar share_wf = 100*r(mean)
    return scalar n_wf = r(N)
end

* Quantile with linear interpolation between order statistics (the pandas and
* numpy default).
capture mata: mata drop q7()
mata:
real scalar q7(real colvector x, real scalar p)
{
    real colvector y
    real scalar n, h, lo, hi
    y = sort(select(x, x :< .), 1)
    n = rows(y)
    if (n == 0) return(.)
    h = (n - 1)*p + 1
    lo = floor(h)
    hi = ceil(h)
    return(y[lo] + (h - lo)*(y[hi] - y[lo]))
}
end

capture program drop quant
program define quant, rclass
    syntax varname [if], p(real)
    marksample touse
    tempname q
    mata: st_numscalar("`q'", q7(st_data(., "`varlist'", "`touse'"), `p'))
    return scalar q = `q'
end

* Export the data in memory as CSV (raw values at full precision). yearnames
* renames y2018 ... y2024 to 2018 ... 2024 in the header.
capture program drop xcsv
program define xcsv
    syntax using/ [, yearnames]
    if "`yearnames'" == "" {
        quietly export delimited using `"`using'"', replace
        exit
    }
    tempfile tmp
    quietly export delimited using `"`tmp'"', replace
    tempname in out
    file open `in' using `"`tmp'"', read text
    file open `out' using `"`using'"', write text replace
    file read `in' line
    local line = ustrregexra(`"`macval(line)'"', ///
        "(^|,)y(20[0-9][0-9])(?=,|$)", "$1$2")
    file write `out' `"`macval(line)'"' _n
    file read `in' line
    while r(eof) == 0 {
        file write `out' `"`macval(line)'"' _n
        file read `in' line
    }
    file close `in'
    file close `out'
end
