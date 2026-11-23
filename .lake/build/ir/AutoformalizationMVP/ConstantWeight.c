// Lean compiler output
// Module: AutoformalizationMVP.ConstantWeight
// Imports: public import Init public meta import Init public import Mathlib
#include <lean/lean.h>
#if defined(__clang__)
#pragma clang diagnostic ignored "-Wunused-parameter"
#pragma clang diagnostic ignored "-Wunused-label"
#elif defined(__GNUC__) && !defined(__CLANG__)
#pragma GCC diagnostic ignored "-Wunused-parameter"
#pragma GCC diagnostic ignored "-Wunused-label"
#pragma GCC diagnostic ignored "-Wunused-but-set-variable"
#endif
#ifdef __cplusplus
extern "C" {
#endif
lean_object* lp_mathlib_Multiset_sub___redArg(lean_object*, lean_object*, lean_object*);
lean_object* l_List_lengthTR___redArg(lean_object*);
lean_object* lean_nat_add(lean_object*, lean_object*);
lean_object* lp_mathlib_Multiset_ndinter___redArg(lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_overlap___redArg(lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_overlap(lean_object*, lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_hamming___redArg(lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_hamming(lean_object*, lean_object*, lean_object*, lean_object*);
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_overlap___redArg(lean_object* v_inst_1_, lean_object* v_a_2_, lean_object* v_b_3_){
_start:
{
lean_object* v___x_4_; lean_object* v___x_5_; 
v___x_4_ = lp_mathlib_Multiset_ndinter___redArg(v_inst_1_, v_a_2_, v_b_3_);
v___x_5_ = l_List_lengthTR___redArg(v___x_4_);
lean_dec(v___x_4_);
return v___x_5_;
}
}
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_overlap(lean_object* v_00_u03b1_6_, lean_object* v_inst_7_, lean_object* v_a_8_, lean_object* v_b_9_){
_start:
{
lean_object* v___x_10_; 
v___x_10_ = lp_autoformalization__mvp_ConstantWeightCodebook_overlap___redArg(v_inst_7_, v_a_8_, v_b_9_);
return v___x_10_;
}
}
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_hamming___redArg(lean_object* v_inst_11_, lean_object* v_a_12_, lean_object* v_b_13_){
_start:
{
lean_object* v___x_14_; lean_object* v___x_15_; lean_object* v___x_16_; lean_object* v___x_17_; lean_object* v___x_18_; 
lean_inc(v_b_13_);
lean_inc(v_a_12_);
lean_inc_ref(v_inst_11_);
v___x_14_ = lp_mathlib_Multiset_sub___redArg(v_inst_11_, v_a_12_, v_b_13_);
v___x_15_ = l_List_lengthTR___redArg(v___x_14_);
lean_dec(v___x_14_);
v___x_16_ = lp_mathlib_Multiset_sub___redArg(v_inst_11_, v_b_13_, v_a_12_);
v___x_17_ = l_List_lengthTR___redArg(v___x_16_);
lean_dec(v___x_16_);
v___x_18_ = lean_nat_add(v___x_15_, v___x_17_);
lean_dec(v___x_17_);
lean_dec(v___x_15_);
return v___x_18_;
}
}
LEAN_EXPORT lean_object* lp_autoformalization__mvp_ConstantWeightCodebook_hamming(lean_object* v_00_u03b1_19_, lean_object* v_inst_20_, lean_object* v_a_21_, lean_object* v_b_22_){
_start:
{
lean_object* v___x_23_; 
v___x_23_ = lp_autoformalization__mvp_ConstantWeightCodebook_hamming___redArg(v_inst_20_, v_a_21_, v_b_22_);
return v___x_23_;
}
}
lean_object* initialize_Init(uint8_t builtin);
lean_object* initialize_Init(uint8_t builtin);
lean_object* initialize_mathlib_Mathlib(uint8_t builtin);
void lean_initialize();
static bool _G_initialized = false;
LEAN_EXPORT lean_object* initialize_autoformalization__mvp_AutoformalizationMVP_ConstantWeight(uint8_t builtin) {
lean_object * res;
if (_G_initialized) return lean_io_result_mk_ok(lean_box(0));
_G_initialized = true;
lean_initialize();
res = initialize_Init(builtin);
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_Init(builtin);
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
res = initialize_mathlib_Mathlib(builtin);
if (lean_io_result_is_error(res)) return res;
lean_dec_ref(res);
return lean_io_result_mk_ok(lean_box(0));
}
#ifdef __cplusplus
}
#endif
