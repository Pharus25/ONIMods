using KSerialization;
using System;
using UnityEngine;

[SerializationConfig(MemberSerialization.OptIn)]
public class Boiler : StateMachineComponent<Boiler.StatesInstance>
{
    private static readonly EventSystem.IntraObjectHandler<Boiler> OnStorageChangeDelegate = new EventSystem.IntraObjectHandler<Boiler>((component, data) => component.OnStorageChanged());

    protected override void OnSpawn()
    {
        base.OnSpawn();
        base.smi.StartSM();
        base.smi.RefreshContainerVisual();
        base.Subscribe<Boiler>((int)GameHashes.OnStorageChange, OnStorageChangeDelegate);
        this.UpdatePower();
    }

    private void OnStorageChanged()
    {
        base.smi.RefreshContainerVisual();
        this.UpdatePower();
    }

    // Heating costs more power than a steam turbine gets back (about 4.05 W per °C for each kg/s), so the boiler is never free energy.
    public void UpdatePower()
    {
        float watts = 0f;
        bool hasLiquid = false;
        foreach (ElementConverter converter in base.GetComponents<ElementConverter>())
        {
            ElementConverter.ConsumedElement input = converter.consumedElements[0];
            float mass = 0f;
            float heat = 0f;
            foreach (GameObject item in this.storage.items)
            {
                PrimaryElement liquid = item == null || !item.HasTag(input.Tag) ? null : item.GetComponent<PrimaryElement>();
                if (liquid != null)
                {
                    mass += liquid.Mass;
                    heat += liquid.Mass * liquid.Temperature;
                }
            }
            if (mass > 0f)
            {
                hasLiquid = true;
                watts += WattsPerDegree * input.MassConsumptionRate * Mathf.Max(0f, converter.outputElements[0].minOutputTemperature - heat / mass);
            }
        }
        // The tank runs dry between batches when the pipe is slow. Keep the last value then, so the displayed load does not jump.
        if (hasLiquid)
        {
            this.energyConsumer.BaseWattageRating = Mathf.Max(this.building.Def.EnergyConsumptionWhenActive, watts);
        }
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

    [MyCmpReq]
    private Storage storage;

    [MyCmpReq]
    private EnergyConsumer energyConsumer;

    [MyCmpReq]
    private Building building;

    // Watts for each °C of heating, for each kg/s of liquid.
    private const float WattsPerDegree = 6f;

    private ElementConverter[] converters;

    // The bubbles in the "working_loop" animation rise to about a third of the window, so any water at all is shown at least this high.
    private const float MinVisibleLevel = 0.35f;

    public class StatesInstance : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler, object>.GameInstance
    {
        public StatesInstance(Boiler smi) : base(smi)
        {
            // The water sits behind the body and shows through the hole of the sight glass, so bubbles and reflections stay on top of it.
            this.meter = new MeterController(base.GetComponent<KBatchedAnimController>(), "meter_target", "meter", Meter.Offset.Behind, Grid.SceneLayer.NoLayer, new string[]
            {
                "meter_target"
            });
        }

        public void RefreshContainerVisual()
        {
            PrimaryElement primaryElement = this.GetFirstPrimaryElement();
            if (primaryElement == null)
            {
                this.meter.SetPositionPercent(0f);
                return;
            }

            GameUtil.TintLiquidSymbolOnBuilding("water", this.meter.meterController, primaryElement.Element);
            this.meter.SetPositionPercent(Mathf.Lerp(MinVisibleLevel, 1f, this.storage.MassStored() / this.storage.capacityKg));
        }

        private PrimaryElement GetFirstPrimaryElement()
        {
            for (int i = 0; i < this.storage.Count; i++)
            {
                GameObject item = this.storage[i];
                if (item == null)
                {
                    continue;
                }

                PrimaryElement primaryElement = item.GetComponent<PrimaryElement>();
                if (primaryElement != null && primaryElement.Mass > 0f)
                {
                    return primaryElement;
                }
            }
            return null;
        }

        [MyCmpGet]
        private Storage storage;

        private MeterController meter;
    }

    public class States : GameStateMachine<Boiler.States, Boiler.StatesInstance, Boiler>
    {
        public override void InitializeStates(out StateMachine.BaseState default_state)
        {
            default_state = this.off;
            this.off.PlayAnim("off").EventTransition(GameHashes.OperationalChanged, this.on, (Boiler.StatesInstance smi) => smi.master.operational.IsOperational);
            this.on.PlayAnim("on").EventTransition(GameHashes.OperationalChanged, this.off, (Boiler.StatesInstance smi) => !smi.master.operational.IsOperational).DefaultState(this.on.waiting);
            this.on.waiting.EventTransition(GameHashes.OnStorageChange, this.on.working_pre, (Boiler.StatesInstance smi) => smi.master.CheckCanConvert());
            this.on.working_pre.PlayAnim("working_pre").OnAnimQueueComplete(this.on.working);
            this.on.working.Enter(delegate (Boiler.StatesInstance smi)
            {
                smi.master.operational.SetActive(true, false);
                smi.RefreshContainerVisual();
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
