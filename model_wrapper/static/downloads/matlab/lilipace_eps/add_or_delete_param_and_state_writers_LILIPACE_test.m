function blks = add_or_delete_param_and_state_writers_LILIPACE(bDel, ...
    bGetNamesOnly)
% this function delets all state writer and parameter writer blocks from
% the LILIPACE model since MATLAB can not open the file again otherwise. If
% bDel = true all "writer" blocks are deleted, otherwise all "writer"
% blocks are added to circumvent this Simulink bug.
% the function returns all blocks it has added or deleted
% if the argument bGetNamesOnly (default false) is true, the block names
% are returned but no block is added or deleted. Otherwise, blocks will be
% added or deleted depending on the value of bDel (default true).

%% input processing
if nargin < 1
    bDel = true;
end

if nargin < 2
    bGetNamesOnly = false;
end

%% main
[blocks2add1, ~] = get_names_root();
[blocks2add2, ~] = get_names_nested();
blks = [blocks2add1; blocks2add2];

% return the names of the blocks without adding or deleting any of them
if bGetNamesOnly
    return;
end

if bDel

    try

        cellfun(@delete_block, blocks2add1)
    catch ME

    end

    try

        cellfun(@delete_block, blocks2add2)
    catch ME

    end

    disp('Deleted the following blocks:')
    fprintf('%s\n', blks{:});

else

    add_blocks_root()
    add_blocks_nested()
    disp('Added the following blocks:')
    fprintf('%s\n', blks{:});

end


end 
% end of function

%% Adding the state blocks functions
function add_blocks_root()

[blocks2add, mdl] = get_names_root();

% SoH - Resistance
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{1});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay']);
set_param(pa, 'StateName', 'soh_I_root_state');
set_param(pa, 'Position',  [305  -580   325  -560]);

% SoH - Capacity
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{2});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay1']);
set_param(pa, 'StateName', 'soh_Q_root_state');
set_param(pa, 'Position',  [305  -540   325  -520]);

% Temperature
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{3});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay8']);
set_param(pa, 'StateName', 'IC_Cell_temp_lilipace');
set_param(pa, 'Position',  [305  -500   325  -480]);

% soc
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{4});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay7']);
set_param(pa, 'StateName', 'SoC_root_state');
set_param(pa, 'Position',  [305  -410   325  -390]);

% RC1 parameter writer
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{5});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay2']);
set_param(pa, 'StateName', 'IC_Cell_Urc1_lilipace');
set_param(pa, 'Position', [305  -260   325  -240]);

% RC2 parameter writer
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{6});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay3']);
set_param(pa, 'StateName', 'IC_Cell_Urc2_lilipace');
set_param(pa, 'Position', [305  -135   325  -115]);

% hi parameter writer
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{7});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay4']);
set_param(pa, 'StateName', 'IC_Cell_hi_lilipace');
set_param(pa, 'Position', [305   -10   325    10]);

% he parameter writer
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{8});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay5']);
set_param(pa, 'StateName', 'IC_Cell_he_lilipace');
set_param(pa, 'Position', [305   115   325   135]);

% cooling fluid parameter writer
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{9});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/input_mapping/Unit Delay6']);
set_param(pa, 'StateName', 'IC_LCS_E_T_Out_lilipace');
set_param(pa, 'Position', [305  -460   325  -440]);

end % end of function

%% Root Function:
% Defines the name of the states
function [blocks2add, mdl] = get_names_root()
mdl = 'LILIPACE_EPS_Model_Wrapper';
load_system(mdl)
init_sys = 'input_mapping/set_initial_conditions';
p = [mdl '/' init_sys];

blocks2add = strcat({p}, ...
    {'/state_write_soh_i'
    '/state_write_soh_q'
    '/state_write_temp'
    '/state_write_SoC'
    '/state_write_URC1'
    '/state_write_URC2'
    '/state_write_hi'
    '/state_write_he'
    '/state_write_LCS_temp'
    });

end % end of function

%% Adding the nested blocks functions
function add_blocks_nested()

[blocks2add, mdl] = get_names_nested();
prm_mdl_path = '/Model';

% model index - add a parameter write block
% pa = add_block('simulink/Signal Routing/Parameter Writer', blocks2add{1});
% set_param(pa, 'ParameterOwnerBlock', ...
%     [mdl prm_mdl_path]);
% set_param(pa, 'ParameterName', 'cellModelSelection_lilipace');
% set_param(pa, 'Position',  [305  -365   325  -345]);

% state writer cell index
pa = add_block('simulink/Signal Routing/State Writer', blocks2add{1});
set_param(pa, 'StateOwnerBlock', ...
    [mdl '/output_mapping/Unit Delay']);
set_param(pa, 'StateName', 'cell_id_string_select_state');
set_param(pa, 'Position', [305  -320   325  -300]);

end % end of function

%% Adding the nested blocks names functions
function [blocks2add, mdl] = get_names_nested()
mdl = 'LILIPACE_EPS_Model_Wrapper';
load_system(mdl)
init_sys = 'input_mapping/set_initial_conditions';
p = [mdl '/' init_sys];

blocks2add = strcat({p}, ...
    {'/state_write_mdl_idx'});       %'/param_write_cell_idx'

end % end of function