"""Strict API allowlist: no execution, modification or account-secret access."""
ALLOWED=frozenset(('initialize','shutdown','last_error','account_info','terminal_info','positions_get','orders_get','history_deals_get','symbol_info','symbol_info_tick','copy_rates_from_pos','copy_rates_range','order_calc_profit','order_calc_margin','copy_ticks_range','symbol_select'))
class ReadOnly:
    def __init__(self,module):object.__setattr__(self,'_module',module)
    def __getattr__(self,name):
        if name not in ALLOWED:raise AttributeError('API not in read-only allowlist')
        return getattr(object.__getattribute__(self,'_module'),name)
