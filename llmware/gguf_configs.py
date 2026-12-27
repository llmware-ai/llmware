
# Copyright 2023-2027 llmware

# Licensed under the Apache License, Version 2.0 (the "License"); you
# may not use this file except in compliance with the License.  You
# may obtain a copy of the License at

# http://www.apache.org/licenses/LICENSE-2.0

# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or
# implied.  See the License for the specific language governing
# permissions and limitations under the License.

"""GGUF Configs module implements a wide range of configuration and formal interface elements to enable GGUF and the
use of llama.cpp as a back-end inference engine.   This module consists of the following major elements:

    1.  Formal ctype interfaces to access C++/C methods and objects in Python
        -- includes exposing ~100 python interfaces in 'add_ctypes_declarations' method
        -- over time, will add more linkages into GGUFGenerativeModel class
    2.  Formal python wrapper objects on major llama.cpp classes - _Model, _Context, _Batch, _TokenDataArray
    3.  Minimal callback function to control verbosity from back-end llama.cpp
    4.  GGUFConfigs - most commonly used configuration items
"""

# PINNED to b10625 - ggml 0.22.0 - llama cpp 0.3.0-dev
# released late August 2026
# note: there are breaking changes from b10625 in Sept - will pick up in rev

import os, sys
import numpy as np
import ctypes
from dataclasses import field

from ctypes import (c_bool, c_char_p ,c_int, c_uint8, c_uint32, c_float,
                    c_size_t, c_void_p, POINTER, Structure,byref)
from typing import NewType
import logging

logger = logging.getLogger("llmware_log")

# pinned to llama cpp b10625 (aug/sept 2026)


LLAMA_ROPE_SCALING_TYPE_UNSPECIFIED = -1
LLAMA_ROPE_SCALING_TYPE_NONE = 0
LLAMA_ROPE_SCALING_TYPE_LINEAR = 1
LLAMA_ROPE_SCALING_TYPE_YARN = 2
LLAMA_ROPE_SCALING_TYPE_LONGROPE = 3
LLAMA_ROPE_SCALING_TYPE_MAX_VALUE = LLAMA_ROPE_SCALING_TYPE_YARN

LLAMA_POOLING_TYPE_UNSPECIFIED = -1
LLAMA_POOLING_TYPE_NONE = 0
LLAMA_POOLING_TYPE_MEAN = 1
LLAMA_POOLING_TYPE_CLS = 2
LLAMA_POOLING_TYPE_LAST = 3
LLAMA_POOLING_TYPE_RANK = 4

LLAMA_ATTENTION_TYPE_UNSPECIFIED = -1
LLAMA_ATTENTION_TYPE_CAUSAL = 0
LLAMA_ATTENTION_TYPE_NON_CAUSAL = 1

LLAMA_SPLIT_MODE_NONE = 0
LLAMA_SPLIT_MODE_LAYER = 1
LLAMA_SPLIT_MODE_ROW = 2


#   Ctypes Struct wrappers that map to llama.cpp C++/C objects
llama_model_p_ctypes = ctypes.c_void_p
llama_context_p_ctypes = ctypes.c_void_p
llama_pos = ctypes.c_int32
llama_token = ctypes.c_int32
llama_token_p = ctypes.POINTER(llama_token)
llama_seq_id = ctypes.c_int32
ggml_backend_sched_eval_callback = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_bool, ctypes.c_void_p)
llama_log_callback = ctypes.CFUNCTYPE(None, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)

llama_grammar_p = ctypes.c_void_p
llama_progress_callback = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_float, ctypes.c_void_p)

llama_memory_t_ctypes = ctypes.c_void_p
llama_vocab_p_ctypes = ctypes.c_void_p

# whisper_log_callback mirrors llama_log_callback
whisper_log_callback = ctypes.CFUNCTYPE(None, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)


class llama_token_data(ctypes.Structure):

    _fields_ = [
        ("id", llama_token),
        ("logit", ctypes.c_float),
        ("p", ctypes.c_float),
    ]

llama_token_data_p = ctypes.POINTER(llama_token_data)

class llama_token_data_array(ctypes.Structure):

    _fields_ = [
        ("data", llama_token_data_p),
        ("size", ctypes.c_size_t),
        ("sorted", ctypes.c_bool),
        ("selected", ctypes.c_int64)
    ]

llama_token_data_array_p = ctypes.POINTER(llama_token_data_array)


class llama_batch(ctypes.Structure):

    _fields_ = [
        ("n_tokens", ctypes.c_int32),
        ("token", ctypes.POINTER(llama_token)),
        ("embd", ctypes.POINTER(ctypes.c_float)),
        ("pos", ctypes.POINTER(llama_pos)),
        ("n_seq_id", ctypes.POINTER(ctypes.c_int32)),
        ("seq_id", ctypes.POINTER(ctypes.POINTER(llama_seq_id))),
        ("logits", ctypes.POINTER(ctypes.c_int8)),

    ]


class llama_model_kv_override_value(ctypes.Union):

    _fields_ = [
        ("val_i64", ctypes.c_int64),
        ("val_f64", ctypes.c_double),
        ("val_bool", ctypes.c_bool),
        ("val_str", ctypes.c_char * 128),
    ]


class llama_model_kv_override(ctypes.Structure):

    _fields_ = [
        ("key", ctypes.c_char * 128),
        ("tag", ctypes.c_int),
        ("value", llama_model_kv_override_value),
    ]


class llama_model_params(ctypes.Structure):

    _fields_ = [

        ("devices", ctypes.c_void_p),
        ("tensor_buft_overrides", ctypes.c_void_p),
        ("n_gpu_layers", ctypes.c_int32),
        ("split_mode", ctypes.c_int),
        ("load_mode", ctypes.c_int),
        ("main_gpu", ctypes.c_int32),
        ("tensor_split", ctypes.POINTER(ctypes.c_float)),
        ("progress_callback", llama_progress_callback),
        ("progress_callback_user_data", ctypes.c_void_p),
        ("kv_overrides", ctypes.POINTER(llama_model_kv_override)),
        ("vocab_only", ctypes.c_bool),

        # deprecated/removed
        # ("use_mmap", ctypes.c_bool),
        # ("use_mlock", ctypes.c_bool),

        ("check_tensors", ctypes.c_bool),
        ("use_extra_bufts", ctypes.c_bool),
        ("no_host", ctypes.c_bool),
        ("no_alloc", ctypes.c_bool),
        ("load_mtp", ctypes.c_bool)
    ]


ggml_abort_callback = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p)

# new - b10625 update

class llama_sampler_seq_config(ctypes.Structure):

    _fields = [
        ("seq_id", llama_seq_id),
        ("sampler", ctypes.c_void_p)
    ]


class llama_context_params(ctypes.Structure):

    _fields_ = [

        ("n_ctx", ctypes.c_uint32),
        ("n_batch", ctypes.c_uint32),
        ("n_ubatch", ctypes.c_uint32),
        ("n_seq_max", ctypes.c_uint32),
        ("n_rs_seq", ctypes.c_uint32),
        ("n_outputs_max", ctypes.c_uint32),
        ("n_outputs_max_per_seq", ctypes.c_uint32),
        ("n_threads", ctypes.c_uint32),
        ("n_threads_batch", ctypes.c_uint32),
        ("ctx_type", ctypes.c_int32),
        ("rope_scaling_type", ctypes.c_int),
        ("pooling_type", ctypes.c_int),
        ("attention_type", ctypes.c_int),
        ("rope_freq_base", ctypes.c_float),
        ("rope_freq_scale", ctypes.c_float),
        ("yarn_ext_factor", ctypes.c_float),
        ("yarn_attn_factor", ctypes.c_float),
        ("yarn_beta_fast", ctypes.c_float),
        ("yarn_beta_slow", ctypes.c_float),
        ("yarn_orig_ctx", ctypes.c_uint32),
        ("defrag_thold", ctypes.c_float),
        ("cb_eval", ggml_backend_sched_eval_callback),
        ("cb_eval_user_data", ctypes.c_void_p),
        ("type_k", ctypes.c_int),
        ("type_v", ctypes.c_int),
        ("abort_callback", ggml_abort_callback),
        ("abort_callback_data", ctypes.c_void_p),
        ("embeddings", ctypes.c_bool),
        ("offload_kqv", ctypes.c_bool),

        # removed/deprecated
        # ("flash_attn", ctypes.c_bool),

        ("no_perf", ctypes.c_bool),
        ("op_offload", ctypes.c_bool),
        ("swa_full", ctypes.c_bool),
        ("kv_unified", ctypes.c_bool),

        # change from sampler to samplers
        # change to POINTER(llama_sampler_seq_config))
        ("samplers", ctypes.POINTER(llama_sampler_seq_config)),

        # change from n_sampler -> n_samplers
        ("n_samplers", ctypes.c_int),

        ("ctx_other", llama_context_p_ctypes)

    ]


class llama_model_quantize_params(ctypes.Structure):

    _fields_ = [
        ("nthread", ctypes.c_int32),
        ("ftype", ctypes.c_int),
        ("output_tensor_type", ctypes.c_int),
        ("token_embedding_type", ctypes.c_int),
        ("allow_requantize", ctypes.c_bool),
        ("quantize_output_tensor", ctypes.c_bool),
        ("only_copy", ctypes.c_bool),
        ("pure", ctypes.c_bool),
        ("keep_split", ctypes.c_bool),
        ("imatrix", ctypes.c_void_p),
        ("kv_overrides", ctypes.c_void_p),
        ("tensor_types", ctypes.c_void_p),
        ("prune_layers", ctypes.c_void_p)
    ]


class llama_logit_bias(ctypes.Structure):

    _fields_ = [
        ("token", llama_token),
        ("bias", ctypes.c_float),
    ]

llama_logit_bias_p = ctypes.POINTER(llama_logit_bias)


class llama_grammar_element(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_int),
        ("value", ctypes.c_uint32),
    ]


class llama_timings(ctypes.Structure):
    _fields_ = [
        ("t_start_ms", ctypes.c_double),
        ("t_end_ms", ctypes.c_double),
        ("t_load_ms", ctypes.c_double),
        ("t_sample_ms", ctypes.c_double),
        ("t_p_eval_ms", ctypes.c_double),
        ("t_eval_ms", ctypes.c_double),
        ("n_sample", ctypes.c_int32),
        ("n_p_eval", ctypes.c_int32),
        ("n_eval", ctypes.c_int32),
    ]

class llama_chat_message(ctypes.Structure):
    _fields_ = [
        ("role", ctypes.c_char_p),
        ("content", ctypes.c_char_p),
    ]

class llama_kv_cache_view_cell(ctypes.Structure):
    _fields_ = [("pos", llama_pos)]

class llama_kv_cache_view(ctypes.Structure):

    _fields_ = [
        ("n_cells", ctypes.c_int32),
        ("n_max_seq", ctypes.c_int32),
        ("token_count", ctypes.c_int32),
        ("used_cells", ctypes.c_int32),
        ("max_contiguous", ctypes.c_int32),
        ("max_contiguous_idx", ctypes.c_int32),
        ("cells", ctypes.POINTER(llama_kv_cache_view_cell)),
        ("cells_sequences", ctypes.POINTER(llama_seq_id)),
    ]

llama_kv_cache_view_p = ctypes.POINTER(llama_kv_cache_view)

class llama_beam_view(ctypes.Structure):
    _fields_ = [
        ("tokens", llama_token_p),
        ("n_tokens", ctypes.c_size_t),
        ("p", ctypes.c_float),
        ("eob", ctypes.c_bool),
    ]


class llama_beams_state(ctypes.Structure):
    _fields_ = [
        ("beam_views", ctypes.POINTER(llama_beam_view)),
        ("n_beams", ctypes.c_size_t),
        ("common_prefix_length", ctypes.c_size_t),
        ("last_call", ctypes.c_bool),
    ]


llama_sampler_context_t = ctypes.c_void_p


class llama_sampler_i(ctypes.Structure):
    ...


class llama_sampler_chain_params(ctypes.Structure):

    _fields_ = [
        ("no_perf", ctypes.c_bool),
    ]


llama_state_seq_flags = ctypes.c_uint32
LLAMA_LOAD_MODE_AUTO = -1
LLAMA_LOAD_MODE_NONE = 0
LLAMA_LOAD_MODE_MMAP = 1
LLAMA_LOAD_MODE_MLOCK = 2
LLAMA_LOAD_MODE_MMAP_MLOCK = 3
LLAMA_LOAD_MODE_DIRECT_IO = 4
LLAMA_CONTEXT_TYPE_DEFAULT = 0
LLAMA_CONTEXT_TYPE_MTP = 1

class llama_sampler(ctypes.Structure):
    _fields_ = [
        ("iface", ctypes.POINTER(llama_sampler_i)),
        ("ctx", llama_sampler_context_t),
    ]


llama_sampler_p_ctypes = ctypes.POINTER(llama_sampler)

llama_sampler_i_backend_init = ctypes.CFUNCTYPE(ctypes.c_bool,
                                                llama_sampler_p_ctypes,
                                                ctypes.c_void_p, ctypes.c_uint32)

llama_sampler_p = ctypes.POINTER(llama_sampler)
llama_sampler_p_ctypes = ctypes.POINTER(llama_sampler)

llama_sampler_chain_get = ctypes.CFUNCTYPE(llama_sampler_p, llama_sampler_p_ctypes, ctypes.c_int32, llama_sampler_p_ctypes)
llama_sampler_chain_n = ctypes.CFUNCTYPE(ctypes.c_int32, llama_sampler_p_ctypes)
llama_sampler_chain_remove = ctypes.CFUNCTYPE(llama_sampler_p , llama_sampler_p_ctypes, ctypes.c_int32, llama_sampler_p_ctypes)
llama_sampler_p_ctypes = ctypes.POINTER(llama_sampler)

llama_sampler_i_name = ctypes.CFUNCTYPE(ctypes.c_char_p, llama_sampler_p_ctypes)

llama_sampler_i_backend_accept = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes, llama_token)

llama_sampler_i_backend_apply = ctypes.CFUNCTYPE(
    None, llama_sampler_p_ctypes, llama_token_data_array_p
)
llama_sampler_i_backend_reset = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes)

llama_sampler_i_clone = ctypes.CFUNCTYPE(llama_sampler_p_ctypes, llama_sampler_p_ctypes)
llama_sampler_i_free = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes)

llama_sampler_i_copy_state = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes, llama_sampler_p_ctypes)
llama_sampler_i_backend_set_input = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes)

llama_sampler_i._fields_ = [

    ("name", llama_sampler_i_name),
    ("backend_accept", llama_sampler_i_backend_accept),
    ("backend_apply", llama_sampler_i_backend_apply),
    ("backend_set_input", llama_sampler_i_backend_set_input),
    ("backend_reset", llama_sampler_i_backend_reset),
    ("copy_state", llama_sampler_i_copy_state),
]

llama_sampler_name = ctypes.CFUNCTYPE(ctypes.c_char_p, llama_sampler_p_ctypes)
llama_sampler_accept = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes, llama_token)
llama_sampler_apply = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes, llama_token_data_array_p)
llama_sampler_reset = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes)
llama_sampler_clone = ctypes.CFUNCTYPE(llama_sampler_p, llama_sampler_p_ctypes)
llama_sampler_free = ctypes.CFUNCTYPE(None, llama_sampler_p_ctypes)
llama_sampler_init_dist = ctypes.CFUNCTYPE(llama_sampler_p, ctypes.c_uint32, llama_sampler_p_ctypes)

llama_sampler_init_softmax = ctypes.CFUNCTYPE(llama_sampler_p, llama_sampler_p_ctypes)

llama_sampler_init_top_k = ctypes.CFUNCTYPE(llama_sampler_p, ctypes.c_int32, llama_sampler_p_ctypes)

llama_sampler_init_top_p = ctypes.CFUNCTYPE(llama_sampler_p, ctypes.c_float, ctypes.c_size_t)
llama_sampler_init_min_p = ctypes.CFUNCTYPE(llama_sampler_p, ctypes.c_float, ctypes.c_size_t)
llama_sampler_init_typical = ctypes.CFUNCTYPE(llama_sampler_p, ctypes.c_float, ctypes.c_size_t)

llama_sampler_init_temp = ctypes.CFUNCTYPE(llama_sampler_p, ctypes.c_float, llama_sampler_p_ctypes)

llama_sampler_init_temp_ext = ctypes.CFUNCTYPE(llama_sampler_p_ctypes, ctypes.c_float, ctypes.c_float, ctypes.c_float)

llama_sampler_init_xtc = ctypes.CFUNCTYPE(llama_sampler_p_ctypes, ctypes.c_float, ctypes.c_float, ctypes.c_size_t, ctypes.c_uint32)

llama_sampler_init_mirostat = ctypes.CFUNCTYPE(llama_sampler_p_ctypes, ctypes.c_int32, ctypes.c_uint32, ctypes.c_float,
                                               ctypes.c_float, ctypes.c_int32)

llama_sampler_init_mirostat_v2 = ctypes.CFUNCTYPE(llama_sampler_p_ctypes, ctypes.c_uint32, ctypes.c_float, ctypes.c_float)

llama_sampler_init_grammar = ctypes.CFUNCTYPE(llama_sampler_p_ctypes, llama_model_p_ctypes, ctypes.c_char_p,ctypes.c_char_p)


def add_ctypes_declarations (_lib):

    """ Exposed methods on llama cpp binary as of January 2026 - roughly aligning to releases up to ~7900 """

    # new - b10625 pin
    llama_version = _lib.llama_version
    llama_version.argtypes = []
    llama_version.restype = ctypes.c_char_p

    llama_sampler_copy = _lib.llama_sampler_copy
    llama_sampler_copy.argtypes = [llama_sampler_p_ctypes, llama_sampler_p_ctypes]
    llama_sampler_copy.restype = ctypes.c_void_p # NONE

    llama_load_mode_name = _lib.llama_load_mode_name
    llama_load_mode_name.argtypes = [ctypes.c_int]
    llama_load_mode_name.restype = ctypes.c_char_p

    llama_load_mode_from_str = _lib.llama_load_mode_from_str
    llama_load_mode_from_str.argtypes = [ctypes.c_char_p]
    llama_load_mode_from_str.restype = ctypes.c_int

    llama_ftype_name = _lib.llama_ftype_name
    llama_ftype_name.argtypes = [ctypes.c_int]
    llama_ftype_name.restype = ctypes.c_char_p

    llama_n_rs_seq = _lib.llama_n_rs_seq
    llama_n_rs_seq.argtypes = [llama_context_p_ctypes]
    llama_n_rs_seq.restype = ctypes.c_uint32

    llama_model_n_layer_nextn = _lib.llama_model_n_layer_nextn
    llama_model_n_layer_nextn.argtypes = [llama_model_p_ctypes]
    llama_model_n_layer_nextn.restype = ctypes.c_int32

    llama_model_meta_key_str = _lib.llama_model_meta_key_str
    llama_model_meta_key_str.argtypes = [ctypes.c_int]
    llama_model_meta_key_str.restype = ctypes.c_char_p

    llama_model_ftype = _lib.llama_model_ftype
    llama_model_ftype.argtypes = [llama_model_p_ctypes]
    llama_model_ftype.restype = ctypes.c_int

    llama_state_seq_get_size_ext = _lib.llama_state_seq_get_size_ext
    llama_state_seq_get_size_ext.argtypes = [llama_context_p_ctypes, llama_seq_id, llama_state_seq_flags]
    llama_state_seq_get_size_ext.restype = ctypes.c_size_t

    llama_state_seq_get_data_ext = _lib.llama_state_seq_get_data_ext
    llama_state_seq_get_data_ext.argtypes = [llama_context_p_ctypes, ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t, llama_seq_id, llama_state_seq_flags]
    llama_state_seq_get_data_ext.restype = ctypes.c_size_t

    llama_state_seq_set_data_ext = _lib.llama_state_seq_set_data_ext
    llama_state_seq_set_data_ext.argtypes = [llama_context_p_ctypes, ctypes.POINTER(ctypes.c_uint8), ctypes.c_size_t, llama_seq_id, llama_state_seq_flags]
    llama_state_seq_set_data_ext.restype = ctypes.c_size_t

    llama_n_threads = _lib.llama_n_threads
    llama_n_threads.argtypes = [llama_context_p_ctypes]
    llama_n_threads.restype = ctypes.c_int32

    llama_n_threads_batch = _lib.llama_n_threads_batch
    llama_n_threads_batch.argtypes = [llama_context_p_ctypes]
    llama_n_threads_batch.restype = ctypes.c_int32

    llama_memory_clear = _lib.llama_memory_clear
    llama_memory_clear.argtypes = [llama_memory_t_ctypes, ctypes.c_bool]
    llama_memory_clear.restype = None

    llama_state_get_size = _lib.llama_state_get_size
    llama_state_get_size.argtypes = [llama_context_p_ctypes]
    llama_state_get_size.restype = ctypes.c_size_t

    llama_sampler_sample = _lib.llama_sampler_sample
    llama_sampler_sample.argtypes = [llama_sampler_p_ctypes, llama_context_p_ctypes, ctypes.c_int32]
    llama_sampler_sample.restype = llama_token

    llama_sampler_chain_init = _lib.llama_sampler_chain_init
    llama_sampler_chain_init.argtypes = [llama_sampler_chain_params]
    llama_sampler_chain_init.restype = llama_sampler_p_ctypes

    llama_sampler_chain_add = _lib.llama_sampler_chain_add

    llama_sampler_chain_add.argtypes = [llama_sampler_p_ctypes, llama_sampler_p_ctypes]
    llama_sampler_chain_add.restype = None

    llama_sampler_init_greedy = _lib.llama_sampler_init_greedy
    llama_sampler_init_greedy.argtypes = []
    llama_sampler_init_greedy.restype = llama_sampler_p

    # major interfaces

    llama_backend_init = _lib.llama_backend_init
    llama_backend_init.argtypes = []
    llama_backend_init.restype = None

    llama_model_default_params = _lib.llama_model_default_params
    llama_model_default_params.argtypes = []
    llama_model_default_params.restype = llama_model_params

    llama_context_default_params = _lib.llama_context_default_params
    llama_context_default_params.argtypes = []
    llama_context_default_params.restype = llama_context_params

    llama_backend_free = _lib.llama_backend_free
    llama_backend_free.argtypes = []
    llama_backend_free.restype = None

    llama_load_model_from_file = _lib.llama_load_model_from_file
    llama_load_model_from_file.argtypes = [ctypes.c_char_p, llama_model_params]
    llama_load_model_from_file.restype = llama_model_p_ctypes

    _lib.llama_max_devices.argtypes = []
    _lib.llama_max_devices.restype = ctypes.c_size_t

    llama_free_model = _lib.llama_free_model
    llama_free_model.argtypes = [llama_model_p_ctypes]
    llama_free_model.restype = None

    llama_init_from_model = _lib.llama_init_from_model
    llama_init_from_model.argtypes = [llama_model_p_ctypes, llama_context_params]
    llama_init_from_model.restype = llama_context_p_ctypes

    # deprecated in favor of llama_init_from_model
    llama_new_context_with_model = _lib.llama_new_context_with_model
    llama_new_context_with_model.argtypes = [llama_model_p_ctypes, llama_context_params]
    llama_new_context_with_model.restype = llama_context_p_ctypes

    llama_free = _lib.llama_free
    llama_free.argtypes = [llama_context_p_ctypes]
    llama_free.restype = None

    llama_time_us = _lib.llama_time_us
    llama_time_us.argtypes = []
    llama_time_us.restype = ctypes.c_int64

    llama_max_devices = _lib.llama_max_devices
    llama_max_devices.argtypes = []
    llama_max_devices.restype = ctypes.c_size_t

    llama_supports_mmap = _lib.llama_supports_mmap
    llama_supports_mmap.argtypes = []
    llama_supports_mmap.restype = ctypes.c_bool

    llama_supports_mlock = _lib.llama_supports_mlock
    llama_supports_mlock.argtypes = []
    llama_supports_mlock.restype = ctypes.c_bool

    llama_supports_gpu_offload = _lib.llama_supports_gpu_offload
    llama_supports_gpu_offload.argtypes = []
    llama_supports_gpu_offload.restype = ctypes.c_bool

    llama_get_model = _lib.llama_get_model
    llama_get_model.argtypes = [llama_context_p_ctypes]
    llama_get_model.restype = llama_model_p_ctypes

    llama_n_ctx = _lib.llama_n_ctx
    llama_n_ctx.argtypes = [llama_context_p_ctypes]
    llama_n_ctx.restype = ctypes.c_uint32

    llama_n_batch = _lib.llama_n_batch
    llama_n_batch.argtypes = [llama_context_p_ctypes]
    llama_n_batch.restype = ctypes.c_uint32

    llama_vocab_type = _lib.llama_vocab_type
    llama_vocab_type.argtypes = [llama_model_p_ctypes]
    llama_vocab_type.restype = ctypes.c_int

    llama_n_vocab = _lib.llama_n_vocab
    llama_n_vocab.argtypes = [ctypes.c_void_p] # [llama_model_p_ctypes]
    llama_n_vocab.restype = ctypes.c_int32

    llama_model_get_vocab = _lib.llama_model_get_vocab
    llama_model_get_vocab.argtypes = [llama_model_p_ctypes]
    llama_model_get_vocab.restype = llama_vocab_p_ctypes

    llama_n_ctx_train = _lib.llama_n_ctx_train
    llama_n_ctx_train.argtypes = [llama_model_p_ctypes]
    llama_n_ctx_train.restype = ctypes.c_int32

    llama_n_embd = _lib.llama_n_embd
    llama_n_embd.argtypes = [llama_model_p_ctypes]
    llama_n_embd.restype = ctypes.c_int32

    llama_model_meta_val_str = _lib.llama_model_meta_val_str
    llama_model_meta_val_str.argtypes = [llama_model_p_ctypes, ctypes.c_char_p, ctypes.c_char_p, ctypes.c_size_t, ]
    llama_model_meta_val_str.restype = ctypes.c_int32

    llama_model_meta_count = _lib.llama_model_meta_count
    llama_model_meta_count.argtypes = [llama_model_p_ctypes]
    llama_model_meta_count.restype = ctypes.c_int32

    llama_model_meta_key_by_index = _lib.llama_model_meta_key_by_index
    llama_model_meta_key_by_index.argtypes = [llama_model_p_ctypes, ctypes.c_int32, ctypes.c_char_p, ctypes.c_size_t, ]
    llama_model_meta_key_by_index.restype = ctypes.c_int32

    llama_model_meta_val_str_by_index = _lib.llama_model_meta_val_str_by_index
    llama_model_meta_val_str_by_index.argtypes = [llama_model_p_ctypes, ctypes.c_int32, ctypes.c_char_p,
                                                  ctypes.c_size_t, ]
    llama_model_meta_val_str_by_index.restype = ctypes.c_int32

    llama_model_desc = _lib.llama_model_desc
    llama_model_desc.argtypes = [llama_model_p_ctypes, ctypes.c_char_p, ctypes.c_size_t]
    llama_model_desc.restype = ctypes.c_int32

    llama_model_size = _lib.llama_model_size
    llama_model_size.argtypes = [llama_model_p_ctypes]
    llama_model_size.restype = ctypes.c_uint64

    llama_model_n_params = _lib.llama_model_n_params
    llama_model_n_params.argtypes = [llama_model_p_ctypes]
    llama_model_n_params.restype = ctypes.c_uint64

    llama_memory_seq_rm = _lib.llama_memory_seq_rm
    llama_memory_seq_rm.argtypes = [llama_memory_t_ctypes, llama_seq_id, llama_pos, llama_pos,]
    llama_memory_seq_rm.restype = ctypes.c_bool

    llama_get_memory = _lib.llama_get_memory
    llama_get_memory.argtypes = [llama_context_p_ctypes]
    llama_get_memory.restype = ctypes.c_void_p

    llama_batch_init = _lib.llama_batch_init
    llama_batch_init.argtypes = [ctypes.c_int32, ctypes.c_int32, ctypes.c_int32]
    llama_batch_init.restype = llama_batch

    llama_batch_free = _lib.llama_batch_free
    llama_batch_free.argtypes = [llama_batch]
    llama_batch_free.restype = None

    llama_decode = _lib.llama_decode
    llama_decode.argtypes = [llama_context_p_ctypes, llama_batch]
    llama_decode.restype = ctypes.c_int32

    llama_set_n_threads = _lib.llama_set_n_threads
    llama_set_n_threads.argtypes = [llama_context_p_ctypes, ctypes.c_uint32, ctypes.c_uint32, ]
    llama_set_n_threads.restype = None

    llama_get_logits = _lib.llama_get_logits
    llama_get_logits.argtypes = [llama_context_p_ctypes]
    llama_get_logits.restype = ctypes.POINTER(ctypes.c_float)

    llama_get_logits_ith = _lib.llama_get_logits_ith
    llama_get_logits_ith.argtypes = [llama_context_p_ctypes, ctypes.c_int32]
    llama_get_logits_ith.restype = ctypes.POINTER(ctypes.c_float)

    llama_get_embeddings = _lib.llama_get_embeddings
    llama_get_embeddings.argtypes = [llama_context_p_ctypes]
    llama_get_embeddings.restype = ctypes.POINTER(ctypes.c_float)

    llama_get_embeddings_ith = _lib.llama_get_embeddings_ith
    llama_get_embeddings_ith.argtypes = [llama_context_p_ctypes, ctypes.c_int32]
    llama_get_embeddings_ith.restype = ctypes.POINTER(ctypes.c_float)

    llama_token_get_text = _lib.llama_token_get_text
    llama_token_get_text.argtypes = [llama_model_p_ctypes, llama_token]
    llama_token_get_text.restype = ctypes.c_char_p

    llama_token_get_score = _lib.llama_token_get_score
    llama_token_get_score.argtypes = [llama_model_p_ctypes, llama_token]
    llama_token_get_score.restype = ctypes.c_float

    llama_token_bos = _lib.llama_token_bos
    llama_token_bos.argtypes = [llama_model_p_ctypes]
    llama_token_bos.restype = llama_token

    llama_token_eos = _lib.llama_token_eos
    llama_token_eos.argtypes = [llama_model_p_ctypes]
    llama_token_eos.restype = llama_token

    llama_token_nl = _lib.llama_token_nl
    llama_token_nl.argtypes = [llama_model_p_ctypes]
    llama_token_nl.restype = llama_token

    llama_add_bos_token = _lib.llama_add_bos_token
    llama_add_bos_token.argtypes = [llama_model_p_ctypes]
    llama_add_bos_token.restype = ctypes.c_int32

    llama_add_eos_token = _lib.llama_add_eos_token
    llama_add_eos_token.argtypes = [llama_model_p_ctypes]
    llama_add_eos_token.restype = ctypes.c_int32

    llama_token_eot = _lib.llama_token_eot
    llama_token_eot.argtypes = [llama_model_p_ctypes]
    llama_token_eot.restype = llama_token

    llama_tokenize = _lib.llama_tokenize
    llama_tokenize.argtypes = [llama_model_p_ctypes, ctypes.c_char_p, ctypes.c_int32, llama_token_p, ctypes.c_int32,
                               ctypes.c_bool, ctypes.c_bool, ]
    llama_tokenize.restype = ctypes.c_int32

    llama_token_to_piece = _lib.llama_token_to_piece
    llama_token_to_piece.argtypes = [llama_model_p_ctypes, llama_token, ctypes.c_char_p, ctypes.c_int32, ]
    llama_token_to_piece.restype = ctypes.c_int32

    llama_grammar_element_p = ctypes.POINTER(llama_grammar_element)

    llama_print_system_info = _lib.llama_print_system_info
    llama_print_system_info.argtypes = []
    llama_print_system_info.restype = ctypes.c_char_p

    llama_log_set = _lib.llama_log_set
    llama_log_set.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    llama_log_set.restype = None

    return _lib


class _LlamaModel:

    """ _LLamaModel is a Python object wrapper around the C pointer to the llama_cpp model object
    that is created upon loading. It does not do much, except provide a 'home' to self.model, which
    points to the loaded gguf model and is used in all methods. """

    _llama_free_model = None

    def __init__(self, _lib, path_model, params):

        self.path_model = path_model
        self.params = params

        self._llama_free_model = _lib.llama_free_model

        self.model = None
        self.sampler = None

        if not os.path.exists(path_model):
            pass

        #   main function call to _lib
        self.model = _lib.llama_load_model_from_file(self.path_model.encode("utf-8"), self.params)

        if self.model is None:
            pass

    def __del__(self):
        if self.model is not None and self._llama_free_model is not None:
            self._llama_free_model(self.model)
            self.model = None


class _LlamaContext:

    """ _LlamaContext is a Python object wrapper around the context object pointer instantiated by llama.cpp.
     The context consists of a combination of a model and set of sampling parameters.   This object does not
     do much, except provide the home to self.ctx which is the context object used for all methods. """

    _llama_free = None

    def __init__(self, _lib, model, params):

        self.model = model
        self.params = params

        self.verbose = True
        self.sampler = None

        self._llama_free = _lib.llama_free

        assert self.model.model is not None

        self.ctx = _lib.llama_init_from_model(self.model.model, self.params)

        self.memory = _lib.llama_get_memory(self.ctx)

        if self.ctx is None:
            pass

    def __del__(self):
        if self.ctx is not None and self._llama_free is not None:
            self._llama_free(self.ctx)
            self.ctx = None


class _LlamaBatch:

    """ _LLamaBatch object is a Python object wrapper around llama_cpp batch object pointer, which is
    used in the generation process. """

    # largely follows implementation from llama-cpp-python

    _llama_batch_free = None

    def __init__(self, _lib, n_tokens, embd, n_seq_max):

        self._n_tokens = n_tokens
        self.embd = embd
        self.n_seq_max = n_seq_max

        self._llama_batch_free = _lib.llama_batch_free

        self.batch = None
        self.batch = _lib.llama_batch_init(self._n_tokens, self.embd, self.n_seq_max)

    def __del__(self):
        if self.batch is not None and self._llama_batch_free is not None:
            self._llama_batch_free(self.batch)
            self.batch = None

    def n_tokens(self):
        assert self.batch is not None
        return self.batch.n_tokens

    def reset(self):
        assert self.batch is not None
        self.batch.n_tokens = 0

    def set_batch(self, batch, n_past, logits_all):
        assert self.batch is not None
        n_tokens = len(batch)
        self.batch.n_tokens = n_tokens
        for i in range(n_tokens):
            self.batch.token[i] = batch[i]
            self.batch.pos[i] = n_past + i
            self.batch.seq_id[i][0] = 0
            self.batch.n_seq_id[i] = 1
            self.batch.logits[i] = logits_all

        self.batch.logits[n_tokens - 1] = True

    def add_sequence(self, batch, seq_id, logits_all):
        assert self.batch is not None
        n_tokens = len(batch)
        n_tokens0 = self.batch.n_tokens
        self.batch.n_tokens += n_tokens
        for i in range(n_tokens):
            j = n_tokens0 + i
            self.batch.token[j] = batch[i]
            self.batch.pos[j] = i
            self.batch.seq_id[j][0] = seq_id
            self.batch.n_seq_id[j] = 1
            self.batch.logits[j] = logits_all
        self.batch.logits[n_tokens - 1] = True


class _LlamaTokenDataArray:

    """_LlamaTokenDataArray is a Python object wrapper around llama_cpp token data array object, which is used as
    input into the generation inference process. """

    #   follows the implementation from llama-cpp-python

    def __init__(self, *, n_vocab):
        self.n_vocab = n_vocab
        self.candidates_data = np.array(
            [],
            dtype=np.dtype(
                [("id", np.intc), ("logit", np.single), ("p", np.single)], align=True
            ),
        )
        self.candidates_data.resize(3, self.n_vocab, refcheck=False)
        self.candidates = llama_token_data_array(
            data=self.candidates_data.ctypes.data_as(llama_token_data_p),
            size=self.n_vocab,
            sorted=False,
        )
        self.default_candidates_data_id = np.arange(self.n_vocab, dtype=np.intc)
        self.default_candidates_data_p = np.zeros(self.n_vocab, dtype=np.single)

    def copy_logits(self, logits):
        self.candidates_data["id"][:] = self.default_candidates_data_id
        self.candidates_data["logit"][:] = logits
        self.candidates_data["p"][:] = self.default_candidates_data_p
        self.candidates.data = self.candidates_data.ctypes.data_as(llama_token_data_p)
        self.candidates.sorted = ctypes.c_bool(False)
        self.candidates.size = ctypes.c_size_t(self.n_vocab)

@llama_log_callback
def llama_log_callback(level, text, user_data):

    """ Controls the display log output from llama.cpp engine - currently exposing two options 'ON' or 'OFF' """

    #   note: reserving level and user_data as options for the future
    #   --adapted from more sophisticated logging mechanism in llama-cpp-python

    if os.environ.get("llama_cpp_verbose") != "OFF":
        print(text.decode("utf-8"), end="", flush=True, file=sys.stderr)
    else:
        # no action taken if verbose is if OFF
        do_nothing = 0


@whisper_log_callback
def whisper_log_callback(level, text, user_data):

    """ Controls the display log output from llama.cpp engine - currently exposing two options 'ON' or 'OFF' """

    #   note: reserving level and user_data as options for the future
    #   --adapted from more sophisticated logging mechanism in llama-cpp-python

    if os.environ.get("whisper_cpp_verbose") != "OFF":
        print(text.decode("utf-8"), end="", flush=True, file=sys.stderr)
    else:
        # no action taken if verbose is if OFF
        do_nothing = 0


class GGUFConfigs:

    """GGUFConfigs is main global configuration object for GGUF Generative Models.   Most of these config items
     do not need to be changed - and should be changed only if you know why you are changing them, as it could
     impact the stability of the back-end llama.cpp library.

     The most common configs are exposed in _conf_libs

     """

    #   note: to "bring your own" llama.cpp custom compiled back-end, set the following:
    #   GGUFConfigs().set_config("custom_lib_path") = "/path/to/your/lib"

    #   please note that there are a lot of small changes in the llama.cpp interfaces
    #   over short periods of time, so please check the interface definitions above,
    #   especially:  llama_model_params and llama_context_params to conform with your branch

    _conf_libs = {"custom_lib_path": None,

                  # --Mac:  uses Mac Metal GPU by default
                  # --Linux / Windows - checks for cuda availability
                  "use_gpu": True,

                  # note this will be used on Windows and Linux, but not Mac
                  "n_gpu_layers": 50,
                  "cuda_driver_min_level": 12.1,
                  "cuda_platforms": ["linux", "win32"],
                  "backend_initialized": False,

                  # min cuda drivers for build of cuda libs
                  "cuda_linux_driver_min": [525, 60],
                  "cuda_windows_driver_min": [528,33],

                  # conservative maximum, depending upon hardware memory
                  "max_output_tokens": 2048,
                  "temperature_default": 0.0,

                  "llama_cpp_verbose": "OFF",
                  "force_gpu": False,
                  "use_macos_accelerate": True,

                  # option to capture and provide the 'first token' of generation
                  # used for GGUF - and implemented for HFGenerative (Pytorch) and
                  # ONNXGenerative classes as well
                  "get_first_token_speed": True,

                  # prebuilt shared libraries included in llmware
                  "windows_x86_lib": "gguf_win_x86",
                  "windows_cuda_lib": "gguf_win_cuda",
                  "windows_arm64_lib": "gguf_win_arm64",
                  "linux_x86_lib": "gguf_linux_x86",
                  "linux_cuda_lib": "gguf_linux_cuda",
                  "linux_aarch64_cuda_lib": "gguf_dgx",
                  "mac_metal_lib": "gguf_mac",

                  # todo: need to check
                  "windows_amd_lib": "gguf_win_amd_vulkan",

                  # prebuilt binaries packaged with llmware - evolving over time

                  "windows_arm64": "llama.dll",
                  "windows_mtmd": "mtmd.dll",
                  "mac_metal_mtmd": "libmtmd.dylib",
                  "linux_x86_mtmd": "libmtmd.so",
                  "linux_cuda_mtmd": "libmtmd.so",
                  "windows_arm64_mtmd": "mtmd.dll",
                  "windows_cuda_mtmd": "mtmd.dll",

                  # prebuilt shared libraries included in llmware
                  "windows": "llama.dll",

                  # alt/og: libllama_win_cuda.dll
                  "windows_cuda": "llama.dll",
                  # "mac_metal": "libllama_mac_metal.dylib",
                  # "mac_metal_no_acc": "libllama_mac_metal_no_acc.dylib",
                  "mac_metal": "libllama.dylib",
                  "mac_x86": "libllama_mac_x86.dylib",
                  "android_arm64": "libllama.so",
                  # standard name for linux libs
                  # "linux_x86_og": "libllama_linux_x86.so",
                  # "linux_cuda_og": "libllama_linux_cuda.so",
                  "linux_x86": "libllama.so",
                  "linux_cuda": "libllama.so",

                  "linux_aarch64_cuda": "libllama.so",

                  # "n_threads": 8,
                  # "n_threads_batch": 8,

                  "n_threads": 6, # max(multiprocessing.cpu_count() // 2, 1),
                  "n_threads_batch": 6, #  max(multiprocessing.cpu_count() // 2, 1),

                  # whisper cpp configs
                  "whisper_cpp_lib_path": None,
                  "whisper_cpp_verbose": "OFF",
                  # turn on for testing/debugging
                  "whisper_cpp_realtime_display": False,
                  "whisper_language": "en",
                  "whisper_sr": 16000,
                  "whisper_strategy": 0,
                  "whisper_threads": 2,
                  "whisper_beam_size": 5,
                  "whisper_greedy_best_of": 5,
                  "whisper_temperature_inc": 0.4,
                  "whisper_tiny_diarize": True,
                  "whisper_remove_segment_markers": False,
                  "whisper_output_format": "text",
                  "whisper_default_model": "whisper-cpp-base-english",

                  # prebuilt shared libraries included in llmware
                  "whisper_mac_metal": "libwhisper_mac_metal_155.dylib",
                  "whisper_windows": "whisper.dll",
                  "whisper_windows_cuda": "whisper.dll",
                  "whisper_windows_arm64": "whisper.dll",
                  "whisper_linux_x86": "libwhisper.so",
                  "whisper_linux_cuda": "libwhisper.so",
                  "whisper_dgx": "libwhisper.so"
    }

    #   note: with temperature used as primary attribute to adjust sampling,
    #   most of the params do not need to be adjusted

    _conf_sampling_params = {"top_k": 40,
                             "top_p": 0.95,
                             "min_p": 0.05,
                             "tfs_z": 1.0,
                             "typical_p": 1.0,
                             "penalty_last_n": 64,
                             "penalty_repeat": 1.1,
                             "penalty_freq": 0.0,
                             "penalty_present": 0.0,
                             "mirostat": 0,
                             "mirostat_tau": 5.0,
                             "mirostat_eta": 0.1,
                             "penalize_nl": True,
                             "logit_bias": {},
                             "cfg_scale": 1.0,
                             "n_probs": 0,
                             "mirostat_mu": field(default_factory=ctypes.c_float)
    }

    _conf_context_params = {"seed": 0xFFFFFFFF,
                            "n_ctx": 2048,
                            "n_batch": 2048,
                            "n_threads": 1,         # check/confirm
                            "n_threads_batch": 1,   # check/confirm
                            "rope_scaling_type": -1,
                            "rope_freq_base": 0.0,
                            "rope_freq_scale": 0.0,
                            "yarn_ext_factor": -1.0,
                            "yarn_attn_factor": 1.0,
                            "yarn_beta_fast": 32.0,
                            "yarn_beta_slow":1.0,
                            "yarn_orig_ctx": 0,
                            "mul_mat_q": True,
                            "logits_all": False,
                            "embedding": False,
                            "offload_kqv": True
    }

    @classmethod
    def get_config(cls, name):
        if name in cls._conf_libs:
            return cls._conf_libs[name]

    @classmethod
    def set_config(cls, name, value):
        cls._conf_libs[name] = value

    @classmethod
    def get_sampling_params(cls):
        return cls._conf_sampling_params

    @classmethod
    def set_intel_vulkan_gpu_on(cls):

        """ Sets the llama cpp backend to Intel Vulkan GPU """

        cls.set_config("windows_x86_lib", "gguf_win_intel_vulkan")

        # Additional GGML parameter settings needed for Intel Vulkan
        os.environ["GGML_VK_DISABLE_COOPMAT"] = "1"
        os.environ["GGML_VK_DISABLE_COOPMAT2"] = "1"
        os.environ["GGML_VK_FORCE_MMVQ"] = "1"

    @classmethod
    def set_intel_vulkan_gpu_off(cls):

        """ Turns off the Intel Vulkan GPU backend and returns to the default
        CPU gguf_win_x86 """

        cls.set_config("windows_x86_lib", "gguf_win_x86")

    @classmethod
    def set_amd_vulkan_gpu_on(cls):

        """ Sets the llama cpp backend to AMD Vulkan GPU """

        cls.set_config("windows_x86_lib", "gguf_win_amd_vulkan")

    @classmethod
    def set_amd_vulkan_gpu_off(cls):

        """ Turns off AMD Vulkan GPU backend and returns to CPU-based gguf_win_x86 """

        cls.set_config("windows_x86_lib", "gguf_win_x86")


#               *** WHISPER CPP CONFIGS START HERE ***

class whisper_token_data(ctypes.Structure):
    _fields_ = [
        ("id", ctypes.c_int),
        ("tid", ctypes.c_int),
        ("p", ctypes.c_float),
        ("plog", ctypes.c_float),
        ("pt", ctypes.c_float),
        ("ptsum", ctypes.c_float),
        ("t0", ctypes.c_int64),
        ("t1", ctypes.c_int64),

        # new param
        ("t_dtw", ctypes.c_int64),

        ("vlen", ctypes.c_float),
    ]


whisper_new_segment_callback = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)

whisper_progress_callback = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p)

whisper_encoder_begin_callback = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)

abort_callback = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p)

whisper_logits_filter_callback = ctypes.CFUNCTYPE(None, ctypes.c_void_p, ctypes.c_void_p,
                                                  ctypes.POINTER(whisper_token_data), ctypes.c_int,
                                                  ctypes.POINTER(ctypes.c_float), ctypes.c_void_p)


class greedy(ctypes.Structure):
    _fields_ = [
        ("best_of", ctypes.c_int),
    ]


class beam_search(ctypes.Structure):
    _fields_ = [
        ("beam_size", ctypes.c_int),
        ("patience", ctypes.c_float),
    ]


class whisper_grammar_element(ctypes.Structure):

    _fields_ = [
        ("whisper_gretype", ctypes.c_int64),
        ("type", ctypes.c_uint32)
    ]



class whisper_vad_default_params(ctypes.Structure):

    _fields_ = [
        ("threshold", ctypes.c_float),
        ("min_speech_duration_ms", ctypes.c_float),
        ("min_silence_duration_ms", ctypes.c_float),
        ("max_speech_duration_ms", ctypes.c_float),
        ("speech_pad_ms", ctypes.c_float),
        ("samples_overlap", ctypes.c_float)
    ]


class whisper_full_params(ctypes.Structure):

    _fields_ = [
        ("strategy", ctypes.c_int),
        ("n_threads", ctypes.c_int),
        ("n_max_text_ctx", ctypes.c_int),
        ("offset_ms", ctypes.c_int),
        ("duration_ms", ctypes.c_int),
        ("translate", ctypes.c_bool),
        ("no_context", ctypes.c_bool),
        ("no_timestamps", ctypes.c_bool),
        ("single_segment", ctypes.c_bool),
        ("print_special", ctypes.c_bool),
        ("print_progress", ctypes.c_bool),
        ("print_realtime", ctypes.c_bool),
        ("print_timestamps", ctypes.c_bool),
        ("token_timestamps", ctypes.c_bool),
        ("thold_pt", ctypes.c_float),
        ("thold_ptsum", ctypes.c_float),
        ("max_len", ctypes.c_int),
        ("split_on_word", ctypes.c_bool),
        ("max_tokens", ctypes.c_int),
        ("debug_mode", ctypes.c_bool),
        ("audio_ctx", ctypes.c_int),
        ("tdrz_enable", ctypes.c_bool),
        ("suppress_regex", ctypes.c_char_p),
        ("initial_prompt", ctypes.c_char_p),
        ("prompt_tokens", ctypes.POINTER(ctypes.c_int)),
        ("prompt_n_tokens", ctypes.c_int),
        ("language", ctypes.c_char_p),
        ("detect_language", ctypes.c_bool),
        ("suppress_blank", ctypes.c_bool),
        ("suppress_nst", ctypes.c_bool),
        ("temperature", ctypes.c_float),
        ("max_initial_ts", ctypes.c_float),
        ("length_penalty", ctypes.c_float),
        ("temperature_inc", ctypes.c_float),
        ("entropy_thold", ctypes.c_float),
        ("logprob_thold", ctypes.c_float),
        ("no_speech_thold", ctypes.c_float),
        ("greedy", greedy),
        ("beam_search", beam_search),
        ("new_segment_callback", whisper_new_segment_callback),
        ("new_segment_callback_user_data", ctypes.c_void_p),
        ("progress_callback", whisper_progress_callback),
        ("progress_callback_user_data", ctypes.c_void_p),
        ("encoder_begin_callback", whisper_encoder_begin_callback),
        ("encoder_begin_callback_user_data", ctypes.c_void_p),
        ("abort_callback", abort_callback),
        ("abort_callback_user_data", ctypes.c_void_p),
        ("logits_filter_callback", whisper_logits_filter_callback),
        ("logits_filter_callback_user_data", ctypes.c_void_p),
        ("grammar_rules", whisper_grammar_element),
        ("n_grammar_rules", ctypes.c_size_t),
        ("i_start_rule", ctypes.c_size_t),
        ("grammar_penalty", ctypes.c_float),
        ("vad", ctypes.c_bool),
        ("vad_model_path", ctypes.c_char_p),
        ("vad_params", whisper_vad_default_params)
    ]


class whisper_full_params_legacy(ctypes.Structure):

    _fields_ = [
        ("strategy", ctypes.c_int),
        ("n_threads", ctypes.c_int),
        ("n_max_text_ctx", ctypes.c_int),
        ("offset_ms", ctypes.c_int),
        ("duration_ms", ctypes.c_int),
        ("translate", ctypes.c_bool),
        ("no_context", ctypes.c_bool),
        ("no_timestamps", ctypes.c_bool),
        ("single_segment", ctypes.c_bool),
        ("print_special", ctypes.c_bool),
        ("print_progress", ctypes.c_bool),
        ("print_realtime", ctypes.c_bool),
        ("print_timestamps", ctypes.c_bool),
        ("token_timestamps", ctypes.c_bool),
        ("thold_pt", ctypes.c_float),
        ("thold_ptsum", ctypes.c_float),
        ("max_len", ctypes.c_int),
        ("split_on_word", ctypes.c_bool),
        ("max_tokens", ctypes.c_int),

        # speed_up removed in later versions
        ("speed_up", ctypes.c_bool),

        ("debug_mode", ctypes.c_bool),
        ("audio_ctx", ctypes.c_int),
        ("tdrz_enable", ctypes.c_bool),
        ("suppress_regex", ctypes.c_char_p),
        ("initial_prompt", ctypes.c_char_p),
        ("prompt_tokens", ctypes.POINTER(ctypes.c_int)),
        ("prompt_n_tokens", ctypes.c_int),
        ("language", ctypes.c_char_p),
        ("detect_language", ctypes.c_bool),
        ("suppress_blank", ctypes.c_bool),

        # update new versions: suppress_non_speech_tokens -> suppress_nst
        ("suppress_non_speech_tokens", ctypes.c_bool),

        ("temperature", ctypes.c_float),
        ("max_initial_ts", ctypes.c_float),
        ("length_penalty", ctypes.c_float),
        ("temperature_inc", ctypes.c_float),
        ("entropy_thold", ctypes.c_float),
        ("logprob_thold", ctypes.c_float),
        ("no_speech_thold", ctypes.c_float),
        ("greedy", greedy),
        ("beam_search", beam_search),
        ("new_segment_callback", whisper_new_segment_callback),
        ("new_segment_callback_user_data", ctypes.c_void_p),
        ("progress_callback", whisper_progress_callback),
        ("progress_callback_user_data", ctypes.c_void_p),
        ("encoder_begin_callback", whisper_encoder_begin_callback),
        ("encoder_begin_callback_user_data", ctypes.c_void_p),
        ("abort_callback", abort_callback),
        ("abort_callback_user_data", ctypes.c_void_p),
        ("logits_filter_callback", whisper_logits_filter_callback),
        ("logits_filter_callback_user_data", ctypes.c_void_p),
        ("grammar_rules", whisper_grammar_element),
        ("n_grammar_rules", ctypes.c_size_t),
        ("i_start_rule", ctypes.c_size_t),
        ("grammar_penalty", ctypes.c_float),

        # new parameters added later:
        # ("vad", ctypes.c_bool),
        # ("vad_model_path", ctypes.c_char_p),
        # ("vad_params", whisper_vad_default_params)
    ]


# insert configs for CLIP Model

mtmd_context_p = NewType("mtmd_context_p", int)
mtmd_context_p_ctypes = c_void_p

mtmd_bitmap_p = NewType("mtmd_bitmap_p", int)
mtmd_bitmap_p_ctypes = c_void_p

mtmd_image_tokens_p = NewType("mtmd_image_tokens_p", int)
mtmd_image_tokens_p_ctypes = c_void_p

mtmd_input_chunk_p = NewType("mtmd_input_chunk_p", int)
mtmd_input_chunk_p_ctypes = c_void_p

mtmd_input_chunks_p = NewType("mtmd_input_chunks_p", int)
mtmd_input_chunks_p_ctypes = c_void_p

mtmd_helper_video_p = NewType("mtmd_helper_video_p", int)
mtmd_helper_video_p_ctypes = c_void_p

MTMD_INPUT_CHUNK_TYPE_TEXT = 0
MTMD_INPUT_CHUNK_TYPE_IMAGE = 1
MTMD_INPUT_CHUNK_TYPE_AUDIO = 2

mtmd_progress_callback = ctypes.CFUNCTYPE(c_bool, c_float, c_void_p)
mtmd_log_callback = ctypes.CFUNCTYPE(None, ctypes.c_int, ctypes.c_char_p, ctypes.c_void_p)

@mtmd_log_callback
def mtmd_log_callback(level, text, user_data):

    """ Controls the display log output from llama.cpp engine - currently exposing two options 'ON' or 'OFF' """

    #   note: reserving level and user_data as options for the future
    #   --adapted from more sophisticated logging mechanism in llama-cpp-python

    if os.environ.get("llama_cpp_verbose") != "OFF":
        print(text.decode("utf-8"), end="", flush=True, file=sys.stderr)
    else:
        # no action taken if verbose is if OFF
        do_nothing = 0


class mtmd_context_params(Structure):

    # Pinned to version b10625 - ggml 0.22.0
    # release from ~ late August 2026
    # updated confirmed - sept 17 2016

    """ This is the updated mtmd context params b10625 """

    _fields_ = [

        ("use_gpu", c_bool),
        ("device", c_void_p),
        ("print_timings", c_bool),
        ("n_threads", c_int),
        ("image_marker", c_char_p),
        ("media_marker", c_char_p),
        ("flash_attn_type", ctypes.c_int),
        ("warmup", ctypes.c_bool),
        ("image_min_tokens", ctypes.c_int),
        ("image_max_tokens", ctypes.c_int),
        ("cb_eval_user_data", ctypes.c_void_p),
        ("cb_eval", ggml_backend_sched_eval_callback),
        ("batch_max_tokens", c_int),
        ("progress_callback", mtmd_progress_callback),
        ("progress_callback_user_data", c_void_p)
    ]


class mtmd_input_text(Structure):

    # confirmed - updated - sept 17, 2026

    _fields_ = [
        ("text", c_char_p),
        ("text_len", c_size_t),
        ("add_special", c_bool),
        ("parse_special", c_bool),
    ]

class mtmd_input_part(Structure):

    _fields_ = [
        ("text", ctypes.POINTER(mtmd_input_text)),
        ("bitmap", mtmd_bitmap_p_ctypes)
    ]


class mtmd_decoder_pos(Structure):
    """Decoder attention position for M-RoPE models."""

    _fields_ = [
        ("t", c_uint32),
        ("x", c_uint32),
        ("y", c_uint32),
        ("z", c_uint32),
    ]


class mtmd_caps(Structure):
    """Capabilities exposed by an mmproj file."""

    _fields_ = [
        ("inp_vision", c_bool),
        ("inp_audio", c_bool),
    ]


class mtmd_gen_audio_info(Structure):

    _fields_ = [
        ("type", c_int),
        ("sample_rate", ctypes.c_int32),
        ("model_variant", c_char_p),
    ]


class mtmd_gen_inp(Structure):

    _fields_ = [
        ("type", c_int),
        ("code0", ctypes.c_int32),
        ("embd", POINTER(c_float)),
        ("top_k", ctypes.c_int32),
        ("top_p", c_float),
        ("seed", c_uint32),
        ("temp", c_float),
        ("codes", POINTER(ctypes.c_int32)),
        ("n_codes", c_size_t),
        ("feats", POINTER(c_float)),
        ("n_feats", c_size_t),
        ("state_data", POINTER(ctypes.c_char)),
        ("state_size", c_size_t),
    ]

class mtmd_gen_out(Structure):

    _fields_ = [
        ("codes", POINTER(ctypes.c_int32)),
        ("n_codes", c_size_t),
        ("feats", POINTER(c_float)),
        ("n_feats", c_size_t),
        ("embd", POINTER(c_float)),
        ("is_eos", c_bool),
        ("audio", POINTER(c_float)),
        ("n_samples", c_size_t),
        ("state_data", POINTER(ctypes.c_char)),
        ("state_size", c_size_t),
    ]


mtmd_bitmap_lazy_callback = ctypes.CFUNCTYPE(
    c_int,
    c_size_t,
    c_void_p,
    POINTER(mtmd_bitmap_p_ctypes),
    POINTER(c_char_p),
)

mtmd_helper_post_decode_callback = ctypes.CFUNCTYPE(
    c_int,
    llama_batch,
    c_void_p,
)


class mtmd_helper_bitmap_wrapper(Structure):
    """Bitmap wrapper returned by MTMD helper media loaders."""

    _fields_ = [
        ("bitmap", mtmd_bitmap_p_ctypes),
        ("video_ctx", mtmd_helper_video_p_ctypes),
    ]


class mtmd_helper_video_info(Structure):
    """Metadata for a decoded video stream."""

    _fields_ = [
        ("width", c_uint32),
        ("height", c_uint32),
        ("fps", c_float),
        ("n_frames", c_int),
    ]


class mtmd_helper_video_init_params(Structure):
    """Parameters for initializing an MTMD helper video stream."""

    _fields_ = [
        ("fps_target", c_float),
        ("ffmpeg_bin_dir", c_char_p),
        ("timestamp_interval_ms", ctypes.c_int64),
    ]


class mtmd_helper_init_opt(Structure):

    _fields_ = [("video_params", mtmd_helper_video_init_params)]


class mtmd_helper_gen_audio_inp(Structure):

    _fields_ = [
        ("seq_id", llama_seq_id),
        ("prompt", c_char_p),
        ("prompt_len", c_size_t),
        ("speaker_ref", mtmd_bitmap_p_ctypes),
        ("lang", c_char_p),
        ("top_k", ctypes.c_int32),
        ("top_p", c_float),
        ("seed", c_uint32),
        ("out_type", c_int),
    ]


def add_libmtmd_ctypes_declarations(_libmtmd):

    mtmd_default_marker = _libmtmd.mtmd_default_marker
    mtmd_default_marker.argtypes = []
    mtmd_default_marker.restype = c_char_p

    mtmd_context_params_default = _libmtmd.mtmd_context_params_default
    mtmd_context_params_default.argtypes = []
    mtmd_context_params_default.restype = mtmd_context_params

    mtmd_init_from_file = _libmtmd.mtmd_init_from_file
    mtmd_init_from_file.argtypes = [c_char_p, llama_model_p_ctypes, mtmd_context_params]
    mtmd_init_from_file.restype = mtmd_context_p_ctypes

    mtmd_free = _libmtmd.mtmd_free
    mtmd_free.argtypes = [mtmd_context_p_ctypes]
    mtmd_free.restype = None

    mtmd_support_vision = _libmtmd.mtmd_support_vision
    mtmd_support_vision.argtypes = [mtmd_context_p_ctypes]
    mtmd_support_vision.restype = c_bool

    mtmd_bitmap_init = _libmtmd.mtmd_bitmap_init
    mtmd_bitmap_init.argtypes = [c_uint32, c_uint32, POINTER(c_uint8)]
    mtmd_bitmap_init.restype = mtmd_bitmap_p_ctypes

    mtmd_bitmap_free = _libmtmd.mtmd_bitmap_free
    mtmd_bitmap_free.argtypes = [mtmd_bitmap_p_ctypes]
    mtmd_bitmap_free.restype = None

    mtmd_input_chunks_init = _libmtmd.mtmd_input_chunks_init
    mtmd_input_chunks_init.argtypes = []
    mtmd_input_chunks_init.restype = mtmd_input_chunks_p_ctypes

    mtmd_input_chunks_free = _libmtmd.mtmd_input_chunks_free
    mtmd_input_chunks_free.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_input_chunks_free.restype = None

    mtmd_input_chunks_size = _libmtmd.mtmd_input_chunks_size
    mtmd_input_chunks_size.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_input_chunks_size.restype = c_size_t

    mtmd_input_chunks_get = _libmtmd.mtmd_input_chunks_get
    mtmd_input_chunks_get.argtypes = [mtmd_input_chunks_p_ctypes, c_size_t]
    mtmd_input_chunks_get.restype = mtmd_input_chunk_p_ctypes

    mtmd_tokenize = _libmtmd.mtmd_tokenize
    mtmd_tokenize.argtypes = [mtmd_context_p_ctypes,
                              mtmd_input_chunks_p_ctypes,
                              POINTER(mtmd_input_text),
                              POINTER(mtmd_bitmap_p_ctypes),
                              c_size_t]
    mtmd_tokenize.restype = c_int

    mtmd_input_chunk_get_n_tokens = _libmtmd.mtmd_input_chunk_get_n_tokens
    mtmd_input_chunk_get_n_tokens.argtypes = [mtmd_input_chunk_p_ctypes]
    mtmd_input_chunk_get_n_tokens.restype = c_size_t

    mtmd_input_chunk_get_type = _libmtmd.mtmd_input_chunk_get_type
    mtmd_input_chunk_get_type.argtypes = [mtmd_input_chunk_p_ctypes]
    mtmd_input_chunk_get_type.restype = c_int

    mtmd_input_chunk_get_tokens_text = _libmtmd.mtmd_input_chunk_get_tokens_text
    mtmd_input_chunk_get_tokens_text.argtypes = [mtmd_input_chunk_p_ctypes, POINTER(c_size_t)]
    mtmd_input_chunk_get_tokens_text.restype = POINTER(llama_token)

    # not in scope for pinned b10625
    mtmd_helper_bitmap_init_from_buf = _libmtmd.mtmd_helper_bitmap_init_from_buf
    mtmd_helper_bitmap_init_from_buf.argtypes = [mtmd_context_p_ctypes,
                                                 POINTER(c_uint8),
                                                 c_size_t,
                                                 c_bool]
                                                 #mtmd_helper_init_opt]
    mtmd_helper_bitmap_init_from_buf.restype = mtmd_helper_bitmap_wrapper

    mtmd_helper_get_n_tokens = _libmtmd.mtmd_helper_get_n_tokens
    mtmd_helper_get_n_tokens.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_helper_get_n_tokens.restype = c_size_t

    mtmd_helper_eval_chunk_single = _libmtmd.mtmd_helper_eval_chunk_single
    mtmd_helper_eval_chunk_single.argtypes = [mtmd_context_p_ctypes,
                                              llama_context_p_ctypes,
                                              mtmd_input_chunk_p_ctypes,
                                              llama_pos, llama_seq_id,
                                              c_int, c_bool, POINTER(llama_pos)]
    mtmd_helper_eval_chunk_single.restype = c_int

    try:
        mtmd_log_set = _libmtmd.mtmd_log_set
        mtmd_log_set.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
        mtmd_log_set.restype = None
    except:
        logger.info(f"add_libtmd_ctypes_declarations - could not add mtmd_log_set")
        pass

    mtmd_helper_get_n_tokens = _libmtmd.mtmd_helper_get_n_tokens
    mtmd_helper_get_n_tokens.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_helper_get_n_tokens.restype = c_size_t

    mtmd_helper_get_n_pos = _libmtmd.mtmd_helper_get_n_pos
    mtmd_helper_get_n_pos.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_helper_get_n_pos.restype = llama_pos

    mtmd_helper_image_get_decoder_pos = _libmtmd.mtmd_helper_image_get_decoder_pos
    mtmd_helper_image_get_decoder_pos.argtypes = [mtmd_image_tokens_p_ctypes,
                                                  llama_pos,
                                                  POINTER(mtmd_decoder_pos)]
    mtmd_helper_image_get_decoder_pos.restype = None

    mtmd_helper_eval_chunks = _libmtmd.mtmd_helper_eval_chunks
    mtmd_helper_eval_chunks.argtypes = [mtmd_context_p_ctypes,
                                        llama_context_p_ctypes,
                                        mtmd_input_chunks_p_ctypes,
                                        llama_pos,
                                        llama_seq_id,
                                        c_int,
                                        c_bool,
                                        POINTER(llama_pos),]
    mtmd_helper_eval_chunks.restype = c_int

    mtmd_helper_eval_chunk_single = _libmtmd.mtmd_helper_eval_chunk_single
    mtmd_helper_eval_chunk_single.argtypes = [
            mtmd_context_p_ctypes,
            llama_context_p_ctypes,
            mtmd_input_chunk_p_ctypes,
            llama_pos,
            llama_seq_id,
            c_int,
            c_bool,
            POINTER(llama_pos),
            ]
    mtmd_helper_eval_chunk_single.restype = c_int

    mtmd_helper_decode_image_chunk = _libmtmd.mtmd_helper_decode_image_chunk
    mtmd_helper_decode_image_chunk.argtypes = [
            mtmd_context_p_ctypes,
            llama_context_p_ctypes,
            mtmd_input_chunk_p_ctypes,
            POINTER(c_float),
            llama_pos,
            llama_seq_id,
            c_int,
            POINTER(llama_pos),
            mtmd_helper_post_decode_callback,
            c_void_p,
        ]
    mtmd_helper_decode_image_chunk.restype = c_int

    mtmd_support_vision = _libmtmd.mtmd_support_vision
    mtmd_support_vision.argtypes = [mtmd_context_p_ctypes]
    mtmd_support_vision.restype = c_bool

    mtmd_input_chunks_init = _libmtmd.mtmd_input_chunks_init
    mtmd_input_chunks_init.argtypes = []
    mtmd_input_chunks_init.restype = mtmd_input_chunks_p_ctypes

    mtmd_input_chunks_free = _libmtmd.mtmd_input_chunks_free
    mtmd_input_chunks_free.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_input_chunks_free.restype = None

    mtmd_input_chunks_size = _libmtmd.mtmd_input_chunks_size
    mtmd_input_chunks_size.argtypes = [mtmd_input_chunks_p_ctypes]
    mtmd_input_chunks_size.restype = c_size_t

    mtmd_input_chunks_get = _libmtmd.mtmd_input_chunks_get
    mtmd_input_chunks_get.argtypes = [mtmd_input_chunks_p_ctypes, c_size_t]
    mtmd_input_chunks_get.restype = mtmd_input_chunk_p_ctypes

    mtmd_input_chunk_get_n_tokens = _libmtmd.mtmd_input_chunk_get_n_tokens
    mtmd_input_chunk_get_n_tokens.argtypes = [mtmd_input_chunk_p_ctypes]
    mtmd_input_chunk_get_n_tokens.restype = c_size_t

    mtmd_input_chunk_get_type = _libmtmd.mtmd_input_chunk_get_type
    mtmd_input_chunk_get_type.argtypes = [mtmd_input_chunk_p_ctypes]
    mtmd_input_chunk_get_type.restype = c_int

    mtmd_input_chunk_get_tokens_text = _libmtmd.mtmd_input_chunk_get_tokens_text
    mtmd_input_chunk_get_tokens_text.argtypes = [mtmd_input_chunk_p_ctypes, POINTER(c_size_t)]
    mtmd_input_chunk_get_tokens_text.restype = POINTER(llama_token)

    mtmd_input_chunk_get_tokens_image = _libmtmd.mtmd_input_chunk_get_tokens_image
    mtmd_input_chunk_get_tokens_image.argtypes = [mtmd_input_chunk_p_ctypes]
    mtmd_input_chunk_get_tokens_image.restype =mtmd_image_tokens_p_ctypes

    mtmd_decode_use_non_causal = _libmtmd.mtmd_decode_use_non_causal
    mtmd_decode_use_non_causal.argtypes = [mtmd_context_p_ctypes, mtmd_input_chunk_p_ctypes]
    mtmd_decode_use_non_causal.restype = c_bool

    mtmd_decode_use_mrope = _libmtmd.mtmd_decode_use_mrope
    mtmd_decode_use_mrope.argtypes = [mtmd_context_p_ctypes]
    mtmd_decode_use_mrope.restype = c_bool

    mtmd_support_audio = _libmtmd.mtmd_support_audio
    mtmd_support_audio.argtypes = [mtmd_context_p_ctypes]
    mtmd_support_audio.restype = c_bool

    mtmd_get_audio_sample_rate = _libmtmd.mtmd_get_audio_sample_rate
    mtmd_get_audio_sample_rate.argtypes = [mtmd_context_p_ctypes]
    mtmd_get_audio_sample_rate.restype = c_int

    mtmd_get_marker = _libmtmd.mtmd_get_marker
    mtmd_get_marker.argtypes = [mtmd_context_p_ctypes]
    mtmd_get_marker.restype = c_char_p

    mtmd_bitmap_init = _libmtmd.mtmd_bitmap_init
    mtmd_bitmap_init.argtypes = [c_uint32, c_uint32, POINTER(c_uint8)]
    mtmd_bitmap_init.restype = mtmd_bitmap_p_ctypes

    return _libmtmd
