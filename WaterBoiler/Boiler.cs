using System;
using KSerialization;

[SerializationConfig(MemberSerialization.OptIn)]
public class Boiler : StateMachineComponent<Boiler.StatesInstance>
{
    protected override void OnSpawn()
    {
        base.OnSpawn();
        base.smi.StartSM();
    }

    private bool CheckCanConvert()
    {
        if (this.converters == null)
        {
            this.converters = base.GetComponents<ElementConverter>();
        }
        for (int i = 0; i < this.converters.Length; i++)
        {
            if (this.converters[i].CanConvertAtAll())
            {
                return true;
            }
        }
        return false;
    }

    [MyCmpGet]
    private Operational operational;

    private ElementConverter[] converters;

    public class StatesInstance : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.GameInstance
    {
        public StatesInstance(Boiler smi) : base(smi)
        {
        }
    }

    public class States : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler>
    {
        public override void InitializeStates(out StateMachine.BaseState default_state)
        {
            default_state = this.off;
            this.off.PlayAnim("off").EventTransition(GameHashes.OperationalChanged, this.on, (Boiler.StatesInstance smi) => smi.master.operational.IsOperational);
            this.on.PlayAnim("on").EventTransition(GameHashes.OperationalChanged, this.off, (Boiler.StatesInstance smi) => !smi.master.operational.IsOperational).DefaultState(this.on.waiting);
            this.on.waiting.EventTransition(GameHashes.OnStorageChange, this.on.working_pre, (Boiler.StatesInstance smi) => smi.master.GetComponent<ElementConverter>().HasEnoughMassToStartConverting(false));
            this.on.working_pre.PlayAnim("working_pre").OnAnimQueueComplete(this.on.working);
            this.on.working.Enter(delegate (Boiler.StatesInstance smi)
            {
                smi.master.operational.SetActive(true, false);
            }).QueueAnim("working_loop", true, null).EventTransition(GameHashes.OnStorageChange, this.on.working_pst, (Boiler.StatesInstance smi) => !smi.master.CheckCanConvert()).Exit(delegate (Boiler.StatesInstance smi)
            {
                smi.master.operational.SetActive(false, false);
            });
            this.on.working_pst.PlayAnim("working_pst").OnAnimQueueComplete(this.on.waiting);
        }

        public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State off;

        public Boiler.States.OnStates on;

        public class OnStates : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State
        {
            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State waiting;

            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State working_pre;

            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State working;

            public GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.State working_pst;
        }
    }
}
